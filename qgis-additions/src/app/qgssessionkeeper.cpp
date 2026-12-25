/***************************************************************************
  qgssessionkeeper.cpp
  --------------------
  Date                 : December 2026
  Copyright            : (C) 2026 by Harrison Stewart
 ***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 2 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/

#include "qgssessionkeeper.h"

#include <algorithm>

#include "qgisapp.h"
#include "qgsapplication.h"
#include "qgsfeatureiterator.h"
#include "qgsgeometry.h"
#include "qgsmessagebar.h"
#include "qgsproject.h"
#include "qgsunsetattributevalue.h"
#include "qgsvectordataprovider.h"
#include "qgsvectorlayer.h"
#include "qgsvectorlayereditbuffer.h"

#include <QDataStream>
#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLocale>
#include <QMessageBox>
#include <QSaveFile>
#include <QStorageInfo>

#include "moc_qgssessionkeeper.cpp"

static const int EVERY_MINUTES = 3;
//! A copy has to be done in the moment that Android leaves an app after it went to the background
static const long long MOST_FEATURES = 300000;

// --- features and values in a file ------------------------------------------------------------------------------------

static QVariant plain( const QVariant &value )
{
  // the default value of a field that is only asked for when the edits are committed has no place in a file
  if ( value.userType() == qMetaTypeId<QgsUnsetAttributeValue>() || !value.metaType().hasRegisteredDataStreamOperators() )
    return QVariant();
  return value;
}

static QVector<QVariant> plain( const QgsAttributes &attributes )
{
  QVector<QVariant> out;
  out.reserve( attributes.size() );
  for ( const QVariant &value : attributes )
    out << plain( value );
  return out;
}

static void writeFeature( QDataStream &out, const QgsFeature &feature )
{
  out << true << plain( feature.attributes() ) << ( feature.hasGeometry() ? feature.geometry().asWkb() : QByteArray() );
}

static QgsFeatureList readFeatures( QDataStream &in, const QgsFields &fields )
{
  QgsFeatureList out;
  bool more = false;
  while ( in >> more, more && in.status() == QDataStream::Ok )
  {
    QVector<QVariant> values;
    QByteArray wkb;
    in >> values >> wkb;
    if ( in.status() != QDataStream::Ok )
      break;
    QgsFeature feature( fields );
    values.resize( fields.count() );
    feature.setAttributes( QgsAttributes( values ) );
    if ( !wkb.isEmpty() )
    {
      QgsGeometry geometry;
      geometry.fromWkb( wkb );
      feature.setGeometry( geometry );
    }
    out << feature;
  }
  return out;
}

static bool isTemporary( const QgsVectorLayer *layer )
{
  return layer->isValid() && layer->dataProvider() && layer->dataProvider()->name() == QLatin1String( "memory" );
}

//! What is in the edit buffer of a layer
static void writeEdits( QDataStream &out, QgsVectorLayer *layer )
{
  QgsVectorLayerEditBuffer *buffer = layer->editBuffer();
  out << buffer->addedAttributes();
  out << buffer->deletedAttributeIds();

  const QgsGeometryMap geometries = buffer->changedGeometries();
  out << static_cast<qint64>( geometries.size() );
  for ( auto it = geometries.constBegin(); it != geometries.constEnd(); ++it )
    out << static_cast<qint64>( it.key() ) << it.value().asWkb();

  const QgsChangedAttributesMap changed = buffer->changedAttributeValues();
  out << static_cast<qint64>( changed.size() );
  for ( auto it = changed.constBegin(); it != changed.constEnd(); ++it )
  {
    QMap<int, QVariant> values;
    for ( auto v = it.value().constBegin(); v != it.value().constEnd(); ++v )
      values.insert( v.key(), plain( v.value() ) );
    out << static_cast<qint64>( it.key() ) << values;
  }

  QList<qint64> deleted;
  const QgsFeatureIds ids = buffer->deletedFeatureIds();
  for ( const QgsFeatureId id : ids )
    deleted << static_cast<qint64>( id );
  out << deleted;

  const QgsFeatureMap added = buffer->addedFeatures();
  for ( const QgsFeature &feature : added )
    writeFeature( out, feature );
  out << false;
}

//! Does the edits again, in a session that can be undone, saved or thrown away as usual
static bool readEdits( QDataStream &in, QgsVectorLayer *layer )
{
  QList<QgsField> addedFields;
  QList<int> deletedFields;
  in >> addedFields >> deletedFields;
  if ( in.status() != QDataStream::Ok || !layer->startEditing() )
    return false;

  layer->beginEditCommand( QgsSessionKeeper::tr( "Restored edits" ) );
  for ( const QgsField &field : std::as_const( addedFields ) )
    layer->addAttribute( field );
  std::sort( deletedFields.begin(), deletedFields.end(), std::greater<int>() );
  for ( const int index : std::as_const( deletedFields ) )
    layer->deleteAttribute( index );

  qint64 count = 0;
  in >> count;
  for ( qint64 i = 0; i < count && in.status() == QDataStream::Ok; ++i )
  {
    qint64 id = 0;
    QByteArray wkb;
    in >> id >> wkb;
    QgsGeometry geometry;
    if ( !wkb.isEmpty() )
      geometry.fromWkb( wkb );
    layer->changeGeometry( id, geometry );
  }

  in >> count;
  for ( qint64 i = 0; i < count && in.status() == QDataStream::Ok; ++i )
  {
    qint64 id = 0;
    QMap<int, QVariant> values;
    in >> id >> values;
    for ( auto it = values.constBegin(); it != values.constEnd(); ++it )
      layer->changeAttributeValue( id, it.key(), it.value() );
  }

  QList<qint64> deleted;
  in >> deleted;
  QgsFeatureIds ids;
  for ( const qint64 id : std::as_const( deleted ) )
    ids << id;
  layer->deleteFeatures( ids );

  QgsFeatureList added = readFeatures( in, layer->fields() );
  layer->addFeatures( added );
  layer->endEditCommand();
  return in.status() == QDataStream::Ok;
}

// --- the keeper -------------------------------------------------------------------------------------------------------

QgsSessionKeeper::QgsSessionKeeper( QgisApp *app )
  : QObject( app )
  , mApp( app )
  , mFolder( QDir( QgsApplication::qgisSettingsDirPath() ).filePath( QStringLiteral( "session" ) ) )
{
  connect( app, &QgisApp::initializationCompleted, this, &QgsSessionKeeper::offer, Qt::QueuedConnection );
  connect( QgsProject::instance(), &QgsProject::projectSaved, this, &QgsSessionKeeper::forget );
  connect( QgsProject::instance(), &QgsProject::cleared, this, &QgsSessionKeeper::forget );
  connect( qApp, &QGuiApplication::applicationStateChanged, this, [this]( Qt::ApplicationState state ) {
    if ( state != Qt::ApplicationActive )
      keep();
  } );
  mTimer.setInterval( EVERY_MINUTES * 60 * 1000 );
  connect( &mTimer, &QTimer::timeout, this, &QgsSessionKeeper::keep );
  mTimer.start();
  connect( &mRoomTimer, &QTimer::timeout, this, &QgsSessionKeeper::checkRoom );
  mRoomTimer.start( 20000 );
}

void QgsSessionKeeper::checkRoom()
{
  static const qint64 MB = 1024 * 1024;
  qint64 left = -1;
  const QString project = QgsProject::instance()->absolutePath();
  for ( const QString &folder : { mFolder.section( '/', 0, -2 ), project } )
  {
    const QStorageInfo storage( folder );
    if ( !folder.isEmpty() && storage.isValid() && storage.isReady() )
      left = left < 0 ? storage.bytesAvailable() : std::min( left, storage.bytesAvailable() );
  }
  if ( left < 0 || left > 200 * MB )
    mWarned = false;
  else if ( left < 100 * MB && !mWarned )
  {
    mWarned = true;
    mApp->messageBar()->pushMessage( tr( "Storage Almost Full" ), tr( "Only %1 MB left on this device. Files written now can end up incomplete." ).arg( left / MB ), Qgis::MessageLevel::Critical, 0 );
  }
}

bool QgsSessionKeeper::hasUnsavedWork() const
{
  const QgsProject *project = QgsProject::instance();
  if ( project->isDirty() && !project->mapLayers().isEmpty() )
    return true;
  const QVector<QgsVectorLayer *> layers = project->layers<QgsVectorLayer *>();
  return std::any_of( layers.begin(), layers.end(), []( const QgsVectorLayer *layer ) { return layer->isModified() || ( isTemporary( layer ) && layer->featureCount() > 0 ); } );
}

void QgsSessionKeeper::keep()
{
  if ( mBusy )
    return;
  if ( !hasUnsavedWork() )
  {
    forget();
    return;
  }

  // first everything into a new folder, then in one step to its place: being stopped halfway leaves the older copy
  mBusy = true;
  const QString fresh = mFolder + QStringLiteral( ".new" );
  QDir( fresh ).removeRecursively();
  if ( QDir().mkpath( fresh ) && write( fresh ) )
  {
    QDir( mFolder ).removeRecursively();
    QDir().rename( fresh, mFolder );
  }
  else
  {
    QDir( fresh ).removeRecursively(); // no room for it: the older copy is better than none
  }
  mBusy = false;
}

void QgsSessionKeeper::forget()
{
  if ( mBusy )
    return;
  QDir( mFolder ).removeRecursively();
  QDir( mFolder + QStringLiteral( ".new" ) ).removeRecursively();
}

bool QgsSessionKeeper::write( const QString &folder )
{
  QgsProject *project = QgsProject::instance();
  const QDir dir( folder );
  if ( !project->writeCopy( dir.filePath( QStringLiteral( "project.qgz" ) ) ) )
    return false;

  long long left = MOST_FEATURES;
  QJsonArray list;
  QStringList tooLarge;
  const QVector<QgsVectorLayer *> layers = project->layers<QgsVectorLayer *>();
  for ( QgsVectorLayer *layer : layers )
  {
    const bool temporary = isTemporary( layer );
    if ( !temporary && !( layer->isModified() && layer->editBuffer() ) )
      continue;
    if ( temporary )
    {
      left -= layer->featureCount();
      if ( left < 0 )
      {
        left += layer->featureCount();
        tooLarge << layer->name();
        continue;
      }
    }

    const QString name = QStringLiteral( "%1.layer" ).arg( list.size() );
    QSaveFile file( dir.filePath( name ) );
    if ( !file.open( QIODevice::WriteOnly ) )
      return false;
    QDataStream out( &file );
    out.setVersion( QDataStream::Qt_6_5 );
    if ( temporary )
    {
      QgsFeature feature;
      QgsFeatureIterator it = layer->getFeatures();
      while ( it.nextFeature( feature ) )
        writeFeature( out, feature );
      out << false;
    }
    else
    {
      writeEdits( out, layer );
    }
    if ( out.status() != QDataStream::Ok || !file.commit() )
      return false;
    list << QJsonObject { { QStringLiteral( "id" ), layer->id() }, { QStringLiteral( "file" ), name }, { QStringLiteral( "temporary" ), temporary } };
  }

  const QJsonObject info {
    { QStringLiteral( "file" ), project->fileName() },
    { QStringLiteral( "relative" ), project->filePathStorage() == Qgis::FilePathType::Relative },
    { QStringLiteral( "time" ), QDateTime::currentDateTime().toString( Qt::ISODate ) },
    { QStringLiteral( "layers" ), list },
    { QStringLiteral( "tooLarge" ), QJsonArray::fromStringList( tooLarge ) },
  };
  QSaveFile file( dir.filePath( QStringLiteral( "session.json" ) ) );
  return file.open( QIODevice::WriteOnly ) && file.write( QJsonDocument( info ).toJson() ) > 0 && file.commit();
}

void QgsSessionKeeper::offer()
{
  // stopped between the last two steps of keep(): session.json is written last, so this copy is complete, and the newest
  const QString fresh = mFolder + QStringLiteral( ".new" );
  if ( QFile::exists( QDir( fresh ).filePath( QStringLiteral( "session.json" ) ) ) )
  {
    QDir( mFolder ).removeRecursively();
    QDir().rename( fresh, mFolder );
  }

  QFile file( QDir( mFolder ).filePath( QStringLiteral( "session.json" ) ) );
  if ( file.open( QIODevice::ReadOnly ) && QgsProject::instance()->mapLayers().isEmpty() )
  {
    const QJsonObject info = QJsonDocument::fromJson( file.readAll() ).object();
    file.close();
    const QString name = QFileInfo( info.value( QStringLiteral( "file" ) ).toString() ).completeBaseName();
    const QString time = QLocale().toString( QDateTime::fromString( info.value( QStringLiteral( "time" ) ).toString(), Qt::ISODate ), QLocale::ShortFormat );
    const QString what = name.isEmpty() ? tr( "a project that had not been saved yet" ) : tr( "the project “%1” with changes that had not been saved" ).arg( name );
    QMessageBox box( QMessageBox::Question, tr( "Restore Your Work" ), tr( "The last session ended with %1. There is a copy from %2.\n\nDo you want to go on where you stopped?" ).arg( what, time ), QMessageBox::Yes | QMessageBox::No, mApp );
    box.setObjectName( QStringLiteral( "mRestoreSession" ) );
    box.setDefaultButton( QMessageBox::Yes );
    if ( box.exec() == QMessageBox::Yes && !restore() )
      mApp->messageBar()->pushWarning( tr( "Restore Your Work" ), tr( "Not everything could be restored. The copy is in %1" ).arg( mFolder + QStringLiteral( ".restored" ) ) );
  }
  mBusy = false;
}

bool QgsSessionKeeper::restore()
{
  // a second copy, in case this one makes the program stop: then it is not offered again and again
  const QString folder = mFolder + QStringLiteral( ".restored" );
  QDir( folder ).removeRecursively();
  if ( !QDir().rename( mFolder, folder ) )
    return false;
  const QDir dir( folder );
  QFile file( dir.filePath( QStringLiteral( "session.json" ) ) );
  if ( !file.open( QIODevice::ReadOnly ) )
    return false;
  const QJsonObject info = QJsonDocument::fromJson( file.readAll() ).object();
  const QString kept = dir.filePath( QStringLiteral( "project.qgz" ) );
  if ( !mApp->addProject( kept ) )
    return false;

  QgsProject *project = QgsProject::instance();
  bool complete = true;
  const QJsonArray layers = info.value( QStringLiteral( "layers" ) ).toArray();
  for ( const QJsonValue &value : layers )
  {
    const QJsonObject item = value.toObject();
    QgsVectorLayer *layer = project->mapLayer<QgsVectorLayer *>( item.value( QStringLiteral( "id" ) ).toString() );
    QFile data( dir.filePath( item.value( QStringLiteral( "file" ) ).toString() ) );
    if ( !layer || !layer->isValid() || !data.open( QIODevice::ReadOnly ) )
    {
      complete = false;
      continue;
    }
    QDataStream in( &data );
    in.setVersion( QDataStream::Qt_6_5 );
    if ( item.value( QStringLiteral( "temporary" ) ).toBool() )
    {
      if ( layer->featureCount() == 0 )
      {
        QgsFeatureList features = readFeatures( in, layer->fields() );
        complete &= in.status() == QDataStream::Ok && layer->dataProvider()->addFeatures( features );
        layer->updateExtents();
      }
    }
    else
    {
      complete &= readEdits( in, layer );
    }
    layer->triggerRepaint();
  }

  // it is the user's project again, not the copy
  mApp->mRecentProjects.erase( std::remove_if( mApp->mRecentProjects.begin(), mApp->mRecentProjects.end(), [&folder]( const auto &recent ) { return recent.path.startsWith( folder ); } ), mApp->mRecentProjects.end() );
  mApp->saveRecentProjects();
  mApp->updateRecentProjectPaths();
  project->setFilePathStorage( info.value( QStringLiteral( "relative" ) ).toBool( true ) ? Qgis::FilePathType::Relative : Qgis::FilePathType::Absolute );
  project->setFileName( info.value( QStringLiteral( "file" ) ).toString() );
  project->setDirty( true );
  mApp->mProjectLastModified = project->lastModified();
  QTimer::singleShot( 10000, this, &QgsSessionKeeper::keep );

  const QJsonArray tooLarge = info.value( QStringLiteral( "tooLarge" ) ).toArray();
  if ( !tooLarge.isEmpty() )
  {
    QStringList names;
    for ( const QJsonValue &value : tooLarge )
      names << value.toString();
    mApp->messageBar()->pushWarning( tr( "Restore Your Work" ), tr( "These temporary layers were too large for the copy and are empty now: %1" ).arg( names.join( QLatin1String( ", " ) ) ) );
  }
  return complete;
}
