/***************************************************************************
  qgsandroidmemory.h
  ------------------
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

#ifndef QGSANDROIDMEMORY_H
#define QGSANDROIDMEMORY_H

#define SIP_NO_FILE

#include <QFile>
#include <QRegularExpression>
#include <QSize>

/**
 * Tells whether there is room for a picture.
 *
 * Desktop systems refuse memory they don't have, or put a part of it on the disk. Android hands it out, and ends the program
 * once the memory is used. A poster at a very high resolution then takes everything that was not saved with it.
 */
inline bool qgsPictureFitsIntoMemory( QSize size )
{
#ifdef Q_OS_ANDROID
  QFile info( QStringLiteral( "/proc/meminfo" ) );
  if ( !info.open( QIODevice::ReadOnly ) )
    return true;
  const QRegularExpression available( QStringLiteral( "MemAvailable:\\s+(\\d+) kB" ) );
  const QRegularExpressionMatch match = available.match( QString::fromLatin1( info.readAll() ) );
  // the layers need some room as well while they are drawn
  return !match.hasMatch() || 4LL * size.width() * size.height() < match.captured( 1 ).toLongLong() * 1024 / 10 * 7;
#else
  Q_UNUSED( size )
  return true;
#endif
}

/**
 * Tells whether \a count layers can each have a picture of their own while the map is drawn, and keep it for the next time.
 *
 * QGIS draws all layers at once that way. On a sharp tablet screen a picture takes over 20 MB, and a hundred layers more than
 * an app gets. The whole memory counts, not what is free now: the pictures of the last time are a part of what is in use.
 */
inline bool qgsLayerPicturesFitIntoMemory( int count, QSize size )
{
#ifdef Q_OS_ANDROID
  static const qint64 sTotal = [] {
    QFile info( QStringLiteral( "/proc/meminfo" ) );
    if ( !info.open( QIODevice::ReadOnly ) )
      return qint64( 0 );
    const QRegularExpressionMatch match = QRegularExpression( QStringLiteral( "MemTotal:\\s+(\\d+) kB" ) ).match( QString::fromLatin1( info.readAll() ) );
    return match.captured( 1 ).toLongLong() * 1024;
  }();
  return sTotal <= 0 || 4LL * count * size.width() * size.height() < sTotal / 5;
#else
  Q_UNUSED( count )
  Q_UNUSED( size )
  return true;
#endif
}

#endif // QGSANDROIDMEMORY_H
