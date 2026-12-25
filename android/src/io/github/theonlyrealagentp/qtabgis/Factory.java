// SPDX-License-Identifier: GPL-2.0-or-later
package io.github.theonlyrealagentp.qtabgis;

import android.app.Activity;
import android.app.AppComponentFactory;
import android.app.Application;
import android.content.Intent;

/**
 * Android's list of recent apps opens the desktop directly. After an update that would be the new program with the old data,
 * so the set-up takes the desktop's place until the data is there. The same when the storage is full.
 */
public final class Factory extends AppComponentFactory {
    private Application app;

    @Override
    public Application instantiateApplication(ClassLoader loader, String name) throws ClassNotFoundException, IllegalAccessException, InstantiationException {
        return app = super.instantiateApplication(loader, name);
    }

    @Override
    public Activity instantiateActivity(ClassLoader loader, String name, Intent intent) throws ClassNotFoundException, IllegalAccessException, InstantiationException {
        if (name.equals(DesktopActivity.class.getName()) && (Install.needed(app) || Install.full(app))) name = SetupActivity.class.getName();
        return super.instantiateActivity(loader, name, intent);
    }
}
