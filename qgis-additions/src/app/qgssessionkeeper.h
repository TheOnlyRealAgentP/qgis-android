/***************************************************************************
  qgssessionkeeper.h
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

#ifndef QGSSESSIONKEEPER_H
#define QGSSESSIONKEEPER_H

#include <QObject>
#include <QString>
#include <QTimer>

class QgisApp;

/**
 * Keeps unsaved work safe on a system that ends programs without asking.
 *
 * Android stops an app in the background whenever it needs the memory. So a copy of everything that is not saved is made
 * when the app goes to the background, and every few minutes: the project, the contents of temporary layers, and edits that
 * were not committed. It is thrown away once the project is saved or closed. If it is still there at the next start, the
 * session ended without a goodbye, and the user is asked whether to go on with it.
 */
class QgsSessionKeeper : public QObject
{
    Q_OBJECT

  public:
    explicit QgsSessionKeeper( QgisApp *app );

    //! Makes the copy, if there is anything that is not saved
    void keep();

    //! Throws the copy away
    void forget();

  private slots:
    void offer();

    //! Android reports a full storage to nobody who writes to the shared folders, so the user hears it from here
    void checkRoom();

  private:
    bool hasUnsavedWork() const;
    bool write( const QString &folder );
    bool restore();

    QgisApp *mApp = nullptr;
    QString mFolder; //!< of the copy
    QTimer mTimer;
    QTimer mRoomTimer;
    bool mWarned = false;
    bool mBusy = true; //!< until the start is over, and while a copy is read or written
};

#endif // QGSSESSIONKEEPER_H
