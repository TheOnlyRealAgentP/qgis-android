// SPDX-License-Identifier: GPL-2.0-or-later
package org.qtproject.qt.android;      // the methods are only open to Qt's own package

import android.app.Activity;
import android.view.View;

/**
 * Qt 6.11 asks for the density of the screen when the display reports a change. That can be a moment before Android has
 * updated the activity: Qt gets the old density, and never asks again. The program is then drawn too small or too large
 * and leaves a part of the screen empty (Android's screen zoom, or a move to another monitor).
 */
public final class QtDensity {
    /** Tells Qt the density again, and the size it has with it. */
    public static void update(Activity activity, View program) {
        QtDisplayManager.updateScreenDensity(activity);
        QtDisplayManager.handleLayoutSizeChanged(program.getWidth(), program.getHeight());
    }
}
