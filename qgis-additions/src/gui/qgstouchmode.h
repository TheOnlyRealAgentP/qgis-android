/***************************************************************************
  qgstouchmode.h
  ---------------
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

#ifndef QGSTOUCHMODE_H
#define QGSTOUCHMODE_H

#define SIP_NO_FILE

#include <memory>

#include "qgis_gui.h"

#include <QElapsedTimer>
#include <QMouseEvent>
#include <QObject>
#include <QPointer>
#include <QStyle>
#include <QTimer>

class QAbstractScrollArea;
class QAction;
class QGraphicsView;
class QMainWindow;
class QTouchEvent;
class QToolBar;
class QWindow;
class QgsTouchPinchPreview;

/**
 * Makes the desktop interface usable with fingers, without taking anything away from mouse and pen.
 *
 * - Maps, layouts, models and profiles: one finger works the current tool, two fingers move and zoom,
 *   a two finger tap zooms out, and a long press is a right click.
 * - Lists, trees, tables, panels and code: swipe to scroll. Hold for a moment and then move to drag.
 * - Everything else: a long press is a right click, and small controls are drawn larger.
 *
 * Mouse and pen events are passed on untouched. The mode is on by default on Android and off elsewhere.
 *
 * \ingroup gui
 */
class GUI_EXPORT QgsTouchMode : public QObject
{
    Q_OBJECT

  public:
    //! The single instance, created with the application.
    static QgsTouchMode *instance();

    //! TRUE if the interface is currently laid out for fingers.
    static bool isActive() { return sActive; }

    //! Turns the mode on or off, and remembers the choice.
    void setActive( bool active );

    //! Checkable "Touch Mode" action for a menu.
    QAction *toggleAction() { return mToggleAction; }

    //! Toolbar with the keys a tablet doesn't have: right click, Esc, Delete, Shift and Ctrl.
    QToolBar *createToolBar( QMainWindow *window );

    //! Gives text and tool icons the size they have on a computer. Called once, before the first window.
    static void setUpSizes();

    //! Returns \a value, or the size a finger needs if that is larger.
    static int pixelMetric( QStyle::PixelMetric metric, int value );

    //! Returns \a size, enlarged to what a finger needs.
    static QSize sizeFromContents( QStyle::ContentsType type, const QStyleOption *option, const QSize &size, const QWidget *widget );

  signals:
    void activeChanged( bool active );

  protected:
    bool eventFilter( QObject *object, QEvent *event ) override;

  private:
    enum class State
    {
      Idle,      //!< No finger down, or not our business
      Pending,   //!< Finger down, not yet clear whether this is a tap, a swipe, a drag or a long press
      Scrolling, //!< Swiping through a list
      Resizing,  //!< Moving the border beside the finger
      Dragging,  //!< The press was handed on, moves go straight through
      Pinching,  //!< Two fingers on a map
      Finished,  //!< Handled. Ignore everything until the fingers are lifted
    };

    explicit QgsTouchMode( QObject *parent );

    void prepareWidget( QWidget *widget );
    bool viewTouchEvent( QGraphicsView *view, QTouchEvent *event );
    void finishPinch();
    bool widgetMouseEvent( QWidget *widget, QMouseEvent *event );
    bool handleNear( QWidget *widget, const QPointF &global );
    void sendToHandle( QEvent::Type type, const QPointF &global, const QMouseEvent *from );
    void deliverPress();
    void resend( QWidget *widget, QEvent *event );
    void holdTimeout();
    void rightClick( QWidget *widget, const QPointF &globalPos );
    void sendMouse( QWidget *widget, const QPointF &pos, Qt::MouseButton button, Qt::MouseButtons buttons, QEvent::Type type );
    void sendKey( int key );
    Qt::KeyboardModifiers modifiers() const;

    static bool sActive;

    QAction *mToggleAction = nullptr;
    QAction *mShiftAction = nullptr;
    QAction *mCtrlAction = nullptr;

    State mState = State::Idle;
    QTimer mHoldTimer;
    QElapsedTimer mPressed;
    QElapsedTimer mClock;
    int mResendLevel = -1;

    // one finger on a widget
    QPointer<QWidget> mWidget;
    QPointer<QAbstractScrollArea> mArea;
    std::unique_ptr<QMouseEvent> mPress;
    bool mIsButton = false;
    QPointer<QWidget> mHandle;
    QPointF mHandleShift;
    bool mHandleSideways = false;
    bool mStoppedScrolling = false;

    // fingers on a map, layout, model or profile
    QPointer<QGraphicsView> mView;
    QPointer<QGraphicsView> mLastView;
    QPointF mLastViewPos;
    QPointF mStartPos;
    QPointF mCurrentPos;
    int mFinger = -1;
    QElapsedTimer mLastTap;
    QPointF mLastTapPos;
    QPointer<QgsTouchPinchPreview> mPreview;
    QPointF mPinchStart;
    QPointF mPinchCenter;
    double mPinchDistance = 1;
    double mPinchScale = 1;
};

#endif // QGSTOUCHMODE_H
