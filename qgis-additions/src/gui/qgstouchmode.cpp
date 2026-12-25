/***************************************************************************
  qgstouchmode.cpp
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

#include "qgstouchmode.h"

#include "qgslayoutview.h"
#include "qgsmapcanvas.h"
#include "qgsapplication.h"
#include "qgsmaptool.h"
#include "qgsmaptopixel.h"
#include "qgsmodelgraphicsview.h"
#include "qgsoptionsdialogbase.h"
#include "qgsplotcanvas.h"
#include "qgssettings.h"

#include <algorithm>
#include <cmath>

#include <QAbstractButton>
#include <QAbstractItemView>
#include <QAbstractSlider>
#include <QAbstractSpinBox>
#include <QAbstractTextDocumentLayout>
#include <QAction>
#include <QApplication>
#include <QComboBox>
#include <QDialog>
#include <QDockWidget>
#include <QFileDialog>
#include <QGestureEvent>
#include <QHeaderView>
#include <QHBoxLayout>
#include <QInputMethod>
#ifdef Q_OS_ANDROID
#include <QJniObject>
#endif
#include <QLabel>
#include <QLineEdit>
#include <QMainWindow>
#include <QMenu>
#include <QMenuBar>
#include <QPainter>
#include <QPointer>
#include <QPointingDevice>
#include <QRegularExpression>
#include <QScreen>
#include <QScrollArea>
#include <QScrollBar>
#include <QScroller>
#include <QSizeGrip>
#include <QSplitterHandle>
#include <QStatusBar>
#include <QStyleHints>
#include <QStyleOption>
#include <QTextBrowser>
#include <QThread>
#include <QToolBar>
#include <QToolButton>
#include <QTouchEvent>
#include <QWindow>

#include "moc_qgstouchmode.cpp"

// The entry points QTest uses: events sent through these are indistinguishable from real ones, so double
// clicks, context menus and keyboard modifiers all follow from them as they do on the desktop.
Q_GUI_EXPORT void qt_handleMouseEvent( QWindow *window, const QPointF &local, const QPointF &global, Qt::MouseButtons state, Qt::MouseButton button, QEvent::Type type, Qt::KeyboardModifiers mods, int timestamp );
Q_GUI_EXPORT void qt_handleKeyEvent( QWindow *window, QEvent::Type type, int key, Qt::KeyboardModifiers mods, const QString &text, bool autorep, ushort count );

// All sizes in device independent pixels, all times in milliseconds
constexpr int MOVE_DISTANCE = 10;   // less than this is a finger wobbling, not moving
constexpr int DRAG_DELAY = 250;     // hold this long before moving to drag instead of scroll
constexpr int HOLD_DELAY = 550;     // hold this long for a right click
constexpr int DOUBLE_TAP_DISTANCE = 40;

bool QgsTouchMode::sActive = false;

/**
 * Shows the map as it was when the second finger came down, moved and scaled with the fingers. The real
 * map is only asked for a new extent once, when the fingers are lifted.
 */
class QgsTouchPinchPreview : public QWidget
{
  public:
    explicit QgsTouchPinchPreview( QGraphicsView *view )
      : QWidget( view->viewport() )
      , mPixmap( view->viewport()->grab() )
      , mBackground( view->backgroundBrush().style() == Qt::NoBrush ? view->palette().brush( QPalette::Base ) : view->backgroundBrush() )
    {
      setAttribute( Qt::WA_TransparentForMouseEvents );
      setAttribute( Qt::WA_OpaquePaintEvent );
      setGeometry( view->viewport()->rect() );
      show();
    }

    void setView( const QTransform &transform )
    {
      mTransform = transform;
      update();
    }

  protected:
    void paintEvent( QPaintEvent * ) override
    {
      QPainter p( this );
      p.fillRect( rect(), mBackground );
      p.setTransform( mTransform, true );
      p.drawPixmap( 0, 0, mPixmap );
    }

  private:
    QPixmap mPixmap;
    QBrush mBackground;
    QTransform mTransform;
};

/**
 * Android draws no frame around windows: without this a dialog has no title, and can't be moved off the
 * part of the map one wants to see.
 */
class QgsTouchTitleBar : public QFrame
{
  public:
    //! Puts a title bar above the contents of \a dialog, unless it has one or can't make room for it
    static void addTo( QDialog *dialog )
    {
      if ( dialog->layout() && !( dialog->windowFlags() & Qt::FramelessWindowHint ) && !dialog->findChild<QWidget *>( QStringLiteral( "mTouchTitleBar" ), Qt::FindDirectChildrenOnly ) )
        new QgsTouchTitleBar( dialog );
    }

  protected:
    bool eventFilter( QObject *object, QEvent *event ) override
    {
      if ( object == mDialog && event->type() == QEvent::Resize )
        setGeometry( 0, 0, mDialog->width(), height() );
      else if ( object == mDialog && event->type() == QEvent::WindowTitleChange )
        updateTitle();
      return QFrame::eventFilter( object, event );
    }

    void mousePressEvent( QMouseEvent *event ) override { mGrip = event->globalPosition().toPoint() - mDialog->pos(); }

    void mouseMoveEvent( QMouseEvent *event ) override
    {
      // the bar itself always stays within reach
      const QRect screen = mDialog->screen()->availableGeometry();
      const QPoint pos = event->globalPosition().toPoint() - mGrip;
      mDialog->move( std::clamp( pos.x(), screen.left() + 120 - width(), screen.right() - 120 ), std::clamp( pos.y(), screen.top(), screen.bottom() - height() ) );
    }

  private:
    explicit QgsTouchTitleBar( QDialog *dialog )
      : QFrame( dialog )
      , mDialog( dialog )
      , mTitle( new QLabel( this ) )
    {
      setObjectName( QStringLiteral( "mTouchTitleBar" ) );
      setAutoFillBackground( true );
      setBackgroundRole( QPalette::Mid );
      QToolButton *close = new QToolButton( this );
      close->setIcon( QgsApplication::getThemeIcon( QStringLiteral( "/mIconClose.svg" ) ) );
      close->setAutoRaise( true );
      close->setFocusPolicy( Qt::NoFocus );
      connect( close, &QToolButton::clicked, dialog, &QWidget::close );
      QHBoxLayout *layout = new QHBoxLayout( this );
      layout->setContentsMargins( 10, 0, 2, 0 );
      layout->addWidget( mTitle, 1 );
      layout->addWidget( close );
      mTitle->setAttribute( Qt::WA_TransparentForMouseEvents );
      mTitle->setSizePolicy( QSizePolicy::Ignored, QSizePolicy::Preferred );
      updateTitle();

      setGeometry( 0, 0, dialog->width(), std::max( 34, sizeHint().height() ) );
      const QMargins margins = dialog->contentsMargins();
      dialog->setContentsMargins( margins.left(), margins.top() + height(), margins.right(), margins.bottom() );
      dialog->installEventFilter( this );
      show();
    }

    void updateTitle() { mTitle->setText( mDialog->windowTitle().remove( QStringLiteral( "[*]" ) ) ); }

    QDialog *mDialog = nullptr;
    QLabel *mTitle = nullptr;
    QPoint mGrip;
};

static double distance( const QPointF &a, const QPointF &b )
{
  return QLineF( a, b ).length();
}

//! The view \a widget is the drawing surface of, if it is one that moves and zooms
static QGraphicsView *zoomableView( QWidget *widget )
{
  QGraphicsView *view = qobject_cast<QGraphicsView *>( widget->parentWidget() );
  if ( view && view->viewport() == widget
       && ( qobject_cast<QgsMapCanvas *>( view ) || qobject_cast<QgsLayoutView *>( view ) || qobject_cast<QgsModelGraphicsView *>( view ) || qobject_cast<QgsPlotCanvas *>( view ) ) )
    return view;
  return nullptr;
}

//! Widgets where a press has to arrive at once, because dragging is what they are for
static bool isHandle( const QWidget *widget )
{
  return qobject_cast<const QAbstractSlider *>( widget ) || qobject_cast<const QSplitterHandle *>( widget )
         || qobject_cast<const QSizeGrip *>( widget ) || qobject_cast<const QMenu *>( widget )
         || qobject_cast<const QMenuBar *>( widget ) || widget->inherits( "QgsColorWidget" )
         || widget->inherits( "QgsGradientStopEditor" ) || widget->inherits( "QwtPlotCanvas" )
         || widget->inherits( "QgsRangeSlider" ) || widget->inherits( "Qgs3DMapCanvas" )
         || widget->objectName() == QLatin1String( "mTouchTitleBar" );
}

//! The nearest list, tree, table, text or panel around \a widget that has something to scroll
static QAbstractScrollArea *scrollAreaFor( QWidget *widget )
{
  for ( QWidget *w = widget; w && !w->isWindow(); w = w->parentWidget() )
  {
    QAbstractScrollArea *area = qobject_cast<QAbstractScrollArea *>( w->parentWidget() );
    if ( !area || area->viewport() != w )
      continue;
    // dragging a header resizes or moves its columns, and a drawing has its own tools
    if ( qobject_cast<QHeaderView *>( area ) || qobject_cast<QGraphicsView *>( area ) )
      return nullptr;
    if ( area->verticalScrollBar()->maximum() > area->verticalScrollBar()->minimum()
         || area->horizontalScrollBar()->maximum() > area->horizontalScrollBar()->minimum() )
      return area;
  }
  return nullptr;
}

#ifdef Q_OS_ANDROID
static void fitAllToScreen( QMainWindow *window );

//! Tells the activity where on the screen the text cursor is, and whether that is in the main window
static void typingAt()
{
  const QWindow *window = QGuiApplication::focusWindow();
  if ( !window )
    return;
  const QInputMethod *keyboard = QGuiApplication::inputMethod();
  const QWidget *widget = QApplication::activeWindow();
  const double margin = 24;      // the rest of the line, and its frame
  const int bottom = static_cast<int>( ( window->mapToGlobal( QPointF( 0, keyboard->cursorRectangle().bottom() ) ).y() + margin ) * window->devicePixelRatio() );
  QJniObject::callStaticMethod<void>( "io/github/theonlyrealagentp/qtabgis/DesktopActivity", "typingAt", "(IZ)V", bottom, static_cast<jboolean>( !widget || qobject_cast<const QMainWindow *>( widget ) ) );
}
#endif

QgsTouchMode *QgsTouchMode::instance()
{
  static QPointer<QgsTouchMode> sInstance;
  if ( !sInstance )
    sInstance = new QgsTouchMode( qApp );
  return sInstance;
}

QgsTouchMode::QgsTouchMode( QObject *parent )
  : QObject( parent )
{
#ifdef Q_OS_ANDROID
  constexpr bool byDefault = true;
#else
  constexpr bool byDefault = false;
#endif
  sActive = QgsSettings().value( QStringLiteral( "qgis/touchMode" ), byDefault ).toBool();

  mToggleAction = new QAction( tr( "Touch Mode" ), this );
  mToggleAction->setObjectName( QStringLiteral( "mActionTouchMode" ) );
  mToggleAction->setCheckable( true );
  mToggleAction->setChecked( sActive );
  mToggleAction->setToolTip( tr( "Swipe to scroll, two fingers to move and zoom, long press for a right click, and larger controls" ) );
  connect( mToggleAction, &QAction::toggled, this, &QgsTouchMode::setActive );

  mShiftAction = new QAction( tr( "Shift" ), this );
  mShiftAction->setCheckable( true );
  mShiftAction->setToolTip( tr( "Hold Shift for the following taps" ) );
  mCtrlAction = new QAction( tr( "Ctrl" ), this );
  mCtrlAction->setCheckable( true );
  mCtrlAction->setToolTip( tr( "Hold Ctrl for the following taps, for example to select several features" ) );

  mClock.start();
  mHoldTimer.setSingleShot( true );
  connect( &mHoldTimer, &QTimer::timeout, this, &QgsTouchMode::holdTimeout );

  // keep the field being typed in above the on-screen keyboard
  connect( QGuiApplication::inputMethod(), &QInputMethod::keyboardRectangleChanged, this, [this] {
    if ( !sActive || !QGuiApplication::inputMethod()->isVisible() )
      return;
    QTimer::singleShot( 100, this, [] {
      QWidget *focus = QApplication::focusWidget();
      for ( QWidget *w = focus; w; w = w->parentWidget() )
      {
        if ( QScrollArea *area = qobject_cast<QScrollArea *>( w ) )
          area->ensureWidgetVisible( focus );
      }
    } );
  } );

#ifdef Q_OS_ANDROID
  // the activity moves the program so that the keyboard never covers the line being typed (DesktopActivity.java)
  connect( qApp, &QGuiApplication::focusWindowChanged, this, &typingAt );
  connect( QGuiApplication::inputMethod(), &QInputMethod::visibleChanged, this, &typingAt );
  connect( QGuiApplication::inputMethod(), &QInputMethod::cursorRectangleChanged, this, &typingAt );

  // After a change of the screen it takes a moment until Android, the screen and the window agree about the size
  QTimer *settled = new QTimer( this );
  settled->setSingleShot( true );
  settled->setInterval( 500 );
  connect( settled, &QTimer::timeout, this, [] {
    const QWidgetList windows = QApplication::topLevelWidgets();
    for ( QWidget *widget : windows )
    {
      if ( QMainWindow *window = widget->isVisible() ? qobject_cast<QMainWindow *>( widget ) : nullptr )
        fitAllToScreen( window );
    }
  } );
  const auto follow = [this, settled]( QScreen *screen ) {
    connect( screen, &QScreen::geometryChanged, settled, qOverload<>( &QTimer::start ) );
    connect( screen, &QScreen::availableGeometryChanged, settled, qOverload<>( &QTimer::start ) );
    connect( screen, &QScreen::logicalDotsPerInchChanged, settled, qOverload<>( &QTimer::start ) );
  };
  const QList<QScreen *> screens = QGuiApplication::screens();
  for ( QScreen *screen : screens )
    follow( screen );
  connect( qApp, &QGuiApplication::screenAdded, this, follow );
  connect( qApp, &QGuiApplication::applicationStateChanged, settled, [settled]( Qt::ApplicationState state ) {
    if ( state == Qt::ApplicationActive )
      settled->start();
  } );

  // Android turns dark in the evening, while the program runs. Widgets with a style sheet, and all in them, keep the
  // colors from when it was read: half of the program would stay light, with black text on dark and white on light.
  connect( QGuiApplication::styleHints(), &QStyleHints::colorSchemeChanged, this, [this] {
    QTimer::singleShot( 0, this, [] {
      QList<QPointer<QWidget>> styled;
      const QWidgetList widgets = QApplication::allWidgets();
      for ( QWidget *widget : widgets )
      {
        if ( !widget->styleSheet().isEmpty() )
          styled << widget;
      }
      for ( const QPointer<QWidget> &widget : std::as_const( styled ) )
      {
        if ( widget )
          widget->setStyleSheet( widget->styleSheet() );
      }
      // the message in the status bar has the text color of the start written into its style
      for ( const QPointer<QWidget> &widget : std::as_const( styled ) )
      {
        if ( widget && widget->parentWidget() && widget->parentWidget()->inherits( "QgsStatusBar" ) && qobject_cast<QLineEdit *>( widget ) )
          widget->setStyleSheet( QStringLiteral( "* { border: 0; background-color: rgba(0, 0, 0, 0); color: %1; }" ).arg( widget->parentWidget()->palette().color( QPalette::WindowText ).name() ) );
      }
    } );
  } );
#endif

  qApp->installEventFilter( this );
}

void QgsTouchMode::setActive( bool active )
{
  if ( active == sActive )
    return;

  sActive = active;
  QgsSettings().setValue( QStringLiteral( "qgis/touchMode" ), active );
  mToggleAction->setChecked( active );
  mShiftAction->setChecked( false );
  mCtrlAction->setChecked( false );
  mState = State::Idle;
  mHoldTimer.stop();

  const QWidgetList widgets = QApplication::allWidgets();
  for ( QWidget *widget : widgets )
  {
    if ( active )
      prepareWidget( widget );
    // every size the style hands out has just changed
    QEvent styleChange( QEvent::StyleChange );
    QCoreApplication::sendEvent( widget, &styleChange );
  }
  emit activeChanged( active );
}

QToolBar *QgsTouchMode::createToolBar( QMainWindow *window )
{
  QToolBar *toolBar = new QToolBar( tr( "Touch Toolbar" ), window );
  toolBar->setObjectName( QStringLiteral( "mTouchKeysToolBar" ) );
  toolBar->setToolButtonStyle( Qt::ToolButtonTextUnderIcon );

  QAction *finish = toolBar->addAction( QgsApplication::getThemeIcon( QStringLiteral( "/mIconSuccess.svg" ) ), tr( "Finish" ) );
  finish->setToolTip( tr( "Finish the current line or polygon (right click). A long press on the map does the same." ) );
  connect( finish, &QAction::triggered, this, [this] {
    if ( mLastView )
      rightClick( mLastView->viewport(), mLastView->viewport()->mapToGlobal( mLastViewPos ) );
  } );
  QAction *escape = toolBar->addAction( QgsApplication::getThemeIcon( QStringLiteral( "/mTaskCancel.svg" ) ), tr( "Esc" ) );
  escape->setToolTip( tr( "Cancel what the current tool is doing" ) );
  connect( escape, &QAction::triggered, this, [this] { sendKey( Qt::Key_Escape ); } );
  QAction *del = toolBar->addAction( QgsApplication::getThemeIcon( QStringLiteral( "/mActionDeleteSelected.svg" ) ), tr( "Delete" ) );
  del->setToolTip( tr( "Delete the selected vertex, feature or item" ) );
  connect( del, &QAction::triggered, this, [this] { sendKey( Qt::Key_Delete ); } );
  mShiftAction->setIcon( QgsApplication::getThemeIcon( QStringLiteral( "/mActionArrowUp.svg" ) ) );
  mCtrlAction->setIcon( QgsApplication::getThemeIcon( QStringLiteral( "/mActionKeyboardShortcuts.svg" ) ) );
  toolBar->addAction( mShiftAction );
  toolBar->addAction( mCtrlAction );

  // The on-screen keyboard takes half of the screen. Panels together ask for more height than what is left, and a window
  // that can't get that low has its lower end cut off, with the line being typed in it. Once the keyboard has been seen
  // the panels share what there is. Not before: a window starts out small, and the panels would stay squeezed.
  connect( QGuiApplication::inputMethod(), &QInputMethod::visibleChanged, window, [window] {
    window->setMinimumHeight( 1 );
    if ( window->windowHandle() )
      window->resize( window->width(), window->windowHandle()->height() );

    // Parts that can't get lower push the ones below them behind the status bar. It is not needed while typing elsewhere.
    QStatusBar *bar = window->findChild<QStatusBar *>( QString(), Qt::FindDirectChildrenOnly );
    if ( !bar )
      return;
    const QWidget *typing = QApplication::focusWidget();
    const bool tight = QGuiApplication::inputMethod()->isVisible() && !( typing && bar->isAncestorOf( typing ) )
                       && window->layout()->minimumSize().height() > window->height();
    if ( tight ? bar->isVisible() : bar->property( "noRoom" ).toBool() )
    {
      bar->setProperty( "noRoom", tight );
      bar->setVisible( !tight );
    }
  } );

  connect( this, &QgsTouchMode::activeChanged, toolBar, &QToolBar::setVisible );
  toolBar->setVisible( sActive );
  return toolBar;
}

Qt::KeyboardModifiers QgsTouchMode::modifiers() const
{
  Qt::KeyboardModifiers mods = QGuiApplication::keyboardModifiers();
  mods.setFlag( Qt::ShiftModifier, mShiftAction->isChecked() );
  mods.setFlag( Qt::ControlModifier, mCtrlAction->isChecked() );
  return mods;
}

//! The bar above the map cuts its text off after one line and offers arrows too small for a finger: up to four lines are shown instead
static void showWholeMessage( QTextBrowser *text )
{
  const int line = text->fontMetrics().lineSpacing();
  const int height = std::min( static_cast<int>( std::ceil( text->document()->size().height() ) ), 4 * line + line / 2 );
  if ( height <= text->height() || height <= line * 3 / 2 )
    return;
  static const QRegularExpression sHeights( QStringLiteral( "max-height:[^;]*; min-height:[^;]*;" ) );
  QString style = text->styleSheet();
  style.replace( sHeights, QStringLiteral( "max-height: %1px; min-height: %1px;" ).arg( height ) );
  if ( style != text->styleSheet() )
    text->setStyleSheet( style );
}

void QgsTouchMode::prepareWidget( QWidget *widget )
{
  if ( QTextBrowser *text = widget->parentWidget() && widget->parentWidget()->inherits( "QgsMessageBarItem" ) ? qobject_cast<QTextBrowser *>( widget ) : nullptr )
  {
    if ( !text->property( "wholeMessage" ).toBool() )        // once, however often it is shown
      connect( text->document()->documentLayout(), &QAbstractTextDocumentLayout::documentSizeChanged, text, [text] { showWholeMessage( text ); }, Qt::QueuedConnection );
    text->setProperty( "wholeMessage", true );
    QTimer::singleShot( 0, text, [text] { showWholeMessage( text ); } );
  }

  // a drawing gets the fingers themselves, everything else keeps the mouse events Qt makes from them
  if ( zoomableView( widget ) )
    widget->setAttribute( Qt::WA_AcceptTouchEvents );
  else if ( QAbstractItemView *view = qobject_cast<QAbstractItemView *>( widget ) )
  {
    view->setVerticalScrollMode( QAbstractItemView::ScrollPerPixel );
    view->setHorizontalScrollMode( QAbstractItemView::ScrollPerPixel );
  }
}

#ifdef Q_OS_ANDROID
//! Leaves out what a narrow status bar has no room for, first the captions, then magnifier and rotation
static void fitStatusBar( QMainWindow *window )
{
  const auto show = [window]( const QString &name, bool room, bool caption ) {
    QWidget *widget = window->findChild<QWidget *>( name );
    if ( widget && caption && !qobject_cast<QLabel *>( widget ) )
      widget = widget->findChild<QLabel *>();
    // only what was hidden here comes back: people can switch parts of the status bar off themselves
    if ( widget && ( room ? widget->property( "noRoom" ).toBool() : !widget->isHidden() ) )
    {
      widget->setProperty( "noRoom", !room );
      widget->setVisible( room );
    }
  };
  for ( const char *name : { "mCoordsEdit", "mScaleWidget", "mMagnifierWidget", "mRotationLabel" } )
    show( QString::fromLatin1( name ), window->width() >= 1200, true );
  for ( const char *name : { "mMagnifierWidget", "mRotationEdit" } )
    show( QString::fromLatin1( name ), window->width() >= 900, false );
  if ( QWidget *search = window->findChild<QWidget *>( QStringLiteral( "LocatorWidget" ) ) )
  {
    if ( !search->property( "fullWidth" ).isValid() )
      search->setProperty( "fullWidth", search->minimumWidth() );
    const int width = search->property( "fullWidth" ).toInt();
    search->setMinimumWidth( window->width() >= 1200 ? width : std::min( width, window->width() / 6 ) );
  }
}

//! The layout and model windows cover the whole program. Without a window frame the only way back would be deep in a menu.
static void addCloseButton( QMainWindow *window )
{
  QMenuBar *bar = qobject_cast<QMenuBar *>( window->menuWidget() );
  if ( !bar || bar->cornerWidget() || window->inherits( "QgisApp" ) )
    return;

  QToolButton *close = new QToolButton( bar );
  close->setObjectName( QStringLiteral( "mTouchCloseWindow" ) );
  close->setIcon( QgsApplication::getThemeIcon( QStringLiteral( "/mIconClose.svg" ) ) );
  close->setText( QgsTouchMode::tr( "Close" ) );
  close->setToolTip( QgsTouchMode::tr( "Back to the main window" ) );
  close->setToolButtonStyle( Qt::ToolButtonTextBesideIcon );
  close->setAutoRaise( true );
  close->setFocusPolicy( Qt::NoFocus );
  QObject::connect( close, &QToolButton::clicked, window, &QWidget::close );
  bar->setCornerWidget( close );
  close->show();
}

//! A main window that once needed more room than the screen has would keep that width, with its right side out of reach
static void fitToScreen( QMainWindow *window )
{
  const QSize screen = window->screen()->availableGeometry().size();
  if ( window->width() > screen.width() )
  {
    window->setMinimumWidth( 1 );      // its parts share what there is
    window->resize( screen.width(), window->height() );
  }
  // The same with many panels below each other. At the very start the window is not in use yet, and has no real size.
  if ( window->height() > screen.height() && window->isActiveWindow() )
  {
    window->setMinimumHeight( 1 );
    window->resize( window->width(), screen.height() );
  }
  // On another monitor, or after a change of Android's screen zoom, a point has another size. The window keeps its number
  // of points and would leave a part of the screen empty.
  if ( window->isActiveWindow() && !QGuiApplication::inputMethod()->isVisible() && ( window->width() < screen.width() || window->height() < screen.height() ) )
    window->resize( screen );
  fitStatusBar( window );
}
#endif

//! A dialog that asks for more than the screen has gets what there is. Its lists and pages, the largest parts, give way.
static void keepOnScreen( QDialog *dialog )
{
  const QRect available = dialog->screen()->availableGeometry();
  if ( dialog->minimumWidth() > available.width() )
    dialog->setMinimumWidth( available.width() );
  if ( dialog->minimumHeight() > available.height() )
    dialog->setMinimumHeight( available.height() );
  if ( available.contains( dialog->geometry() ) )
    return;

  dialog->resize( dialog->size().boundedTo( available.size() ) );
  QRect inside( dialog->pos(), dialog->size() );
  inside.moveLeft( std::clamp( inside.left(), available.left(), available.left() + available.width() - inside.width() ) );
  inside.moveTop( std::clamp( inside.top(), available.top(), available.top() + available.height() - inside.height() ) );
  dialog->move( inside.topLeft() );
}

static void fitToScreen( QDialog *dialog )
{
  const QRect available = dialog->screen()->availableGeometry();
  QSize size = dialog->size();
  // there is no window frame to pull, so the dialogs with a lot in them start large
  if ( qobject_cast<QFileDialog *>( dialog ) || qobject_cast<QgsOptionsDialogBase *>( dialog ) || dialog->inherits( "QgsProcessingAlgorithmDialogBase" ) )
    size = size.expandedTo( available.size() * 0.8 );
  size = size.boundedTo( available.size() );
  keepOnScreen( dialog );
  if ( size == dialog->size() && available.contains( dialog->geometry() ) )
    return;

  dialog->resize( size );
  QRect centered( QPoint(), dialog->size() );
  centered.moveCenter( available.center() );
  dialog->move( centered.topLeft() );
}

#ifdef Q_OS_ANDROID
//! The main window, and with it the dialogs in front of it
static void fitAllToScreen( QMainWindow *window )
{
  fitToScreen( window );
  // the screen may have been turned, or now be shared with another app; the keyboard only comes and goes
  if ( QGuiApplication::inputMethod()->isVisible() )
    return;
  const QWidgetList windows = QApplication::topLevelWidgets();
  for ( QWidget *other : windows )
  {
    if ( QDialog *dialog = other->isVisible() ? qobject_cast<QDialog *>( other ) : nullptr )
      keepOnScreen( dialog );
  }
}
#endif

bool QgsTouchMode::eventFilter( QObject *object, QEvent *event )
{
#ifdef Q_OS_ANDROID
  // Back closes the menu or window in front, or cancels the current tool. It never quits the application.
  if ( event->type() == QEvent::KeyPress || event->type() == QEvent::KeyRelease )
  {
    if ( static_cast<QKeyEvent *>( event )->key() == Qt::Key_Back )
    {
      if ( event->type() == QEvent::KeyRelease )
      {
        const QPointer<QWidget> front = QApplication::activePopupWidget() || QApplication::activeModalWidget() ? nullptr : QApplication::activeWindow();
        sendKey( Qt::Key_Escape );
        // A second map, a table or a panel in its own window covers the program, and does not listen to Escape
        if ( front )
          QTimer::singleShot( 30, this, [front] {
            if ( !front || !front->isVisible() || QApplication::activeWindow() != front )
              return;
            if ( QDockWidget *panel = qobject_cast<QDockWidget *>( front ) )
              panel->setFloating( false );
            else if ( qobject_cast<QDialog *>( front ) )
              front->close();
          } );
      }
      event->accept();
      return true;
    }
  }
  // Asked again when the window is ready for use: at the start its size can come before the size of the screen
  if ( ( event->type() == QEvent::Resize || event->type() == QEvent::WindowActivate || event->type() == QEvent::DevicePixelRatioChange ) && object->isWidgetType() )
  {
    QMainWindow *window = qobject_cast<QMainWindow *>( object );
    if ( window && window->isWindow() )
      QTimer::singleShot( 0, window, [window] { fitAllToScreen( window ); } );
  }
#endif

  // a press sent on by ourselves is not to be held back again. But it may open a dialog, which then has an
  // event loop of its own inside that press, and what happens in there is new.
  const bool resending = mResendLevel == QThread::currentThread()->loopLevel();
  if ( !sActive || !object->isWidgetType() || ( resending && event->type() != QEvent::Show ) )
    return false;

  QWidget *widget = static_cast<QWidget *>( object );
  switch ( event->type() )
  {
    case QEvent::Show:
    {
      prepareWidget( widget );
#ifdef Q_OS_ANDROID
      if ( QMainWindow *window = widget->isWindow() ? qobject_cast<QMainWindow *>( widget ) : nullptr )
        addCloseButton( window );
#endif
      if ( QDialog *dialog = widget->isWindow() ? qobject_cast<QDialog *>( widget ) : nullptr )
      {
        if ( QGuiApplication::platformName() == QLatin1String( "android" ) || qEnvironmentVariableIsSet( "QGIS_TOUCH_TITLE_BARS" ) )
        {
          QgsTouchTitleBar::addTo( dialog );
          dialog->resize( dialog->size().expandedTo( QSize( 0, dialog->sizeHint().height() ) ) );
        }
        fitToScreen( dialog );
        // QGIS puts back the size and place the dialog had last time, right after this
        QTimer::singleShot( 0, dialog, [dialog] { fitToScreen( dialog ); } );
      }
      return false;
    }

    // another page can ask for more room than the one before
    case QEvent::Resize:
    {
      QDialog *dialog = widget->isWindow() && widget->isVisible() ? qobject_cast<QDialog *>( widget ) : nullptr;
      if ( dialog && !dialog->screen()->availableGeometry().contains( dialog->geometry() ) )
        QTimer::singleShot( 0, dialog, [dialog] { keepOnScreen( dialog ); } );
      return false;
    }

    case QEvent::TouchBegin:
    case QEvent::TouchUpdate:
    case QEvent::TouchEnd:
    case QEvent::TouchCancel:
      if ( QGraphicsView *view = zoomableView( widget ) )
        return viewTouchEvent( view, static_cast<QTouchEvent *>( event ) );
      return false;

    case QEvent::Gesture:
    case QEvent::GestureOverride:
      // the canvas's own pinch and long press would come on top of ours
      return qobject_cast<QMainWindow *>( widget ) || ( qobject_cast<QGraphicsView *>( widget ) && static_cast<QGestureEvent *>( event )->gesture( Qt::PinchGesture ) );

    case QEvent::MouseButtonPress:
    case QEvent::MouseButtonDblClick:
    case QEvent::MouseMove:
    case QEvent::MouseButtonRelease:
    {
      QMouseEvent *mouse = static_cast<QMouseEvent *>( event );
      if ( mouse->source() != Qt::MouseEventSynthesizedByQt || mouse->deviceType() != QInputDevice::DeviceType::TouchScreen )
        return false;
      return widgetMouseEvent( widget, mouse );
    }

    default:
      return false;
  }
}

//
// Fingers on a map, layout, model or profile
//

bool QgsTouchMode::viewTouchEvent( QGraphicsView *view, QTouchEvent *event )
{
  QWidget *viewport = view->viewport();
  const QList<QEventPoint> points = event->points();

  if ( event->type() == QEvent::TouchCancel )
  {
    mHoldTimer.stop();
    if ( mState == State::Dragging )
      sendMouse( viewport, mCurrentPos, Qt::LeftButton, Qt::NoButton, QEvent::MouseButtonRelease );
    delete mPreview;
    mState = State::Idle;
    return true;
  }

  if ( event->type() == QEvent::TouchBegin )
  {
    // something lying on top of the map, such as a message or a floating toolbar
    if ( viewport->childAt( points.first().position().toPoint() ) )
      return false;

    mPress.reset();
    mView = view;
    mLastView = view;
    mFinger = points.first().id();
    mStartPos = mCurrentPos = points.first().position();
    mState = State::Pending;
    mPressed.start();
    mHoldTimer.start( HOLD_DELAY );
  }
  event->accept();

  if ( view != mView )
    return true;

  QList<QPointF> down;
  for ( const QEventPoint &point : points )
  {
    if ( point.state() != QEventPoint::State::Released )
      down << point.position();
    if ( point.id() == mFinger )
      mCurrentPos = point.position();
  }

  const bool panning = qobject_cast<QgsMapCanvas *>( view ) && mState == State::Dragging
                       && static_cast<QgsMapCanvas *>( view )->mapTool()
                       && static_cast<QgsMapCanvas *>( view )->mapTool()->inherits( "QgsMapToolPan" );

  if ( down.size() >= 2 && ( mState == State::Pending || panning ) )
  {
    mHoldTimer.stop();
    if ( panning )
      sendMouse( viewport, mCurrentPos, Qt::LeftButton, Qt::NoButton, QEvent::MouseButtonRelease );
    mPinchStart = mPinchCenter = ( down.at( 0 ) + down.at( 1 ) ) / 2;
    mPinchDistance = std::max( 1.0, distance( down.at( 0 ), down.at( 1 ) ) );
    mPinchScale = 1;
    mPreview = new QgsTouchPinchPreview( view );
    mState = State::Pinching;
    return true;
  }

  switch ( mState )
  {
    case State::Pending:
      if ( down.isEmpty() )
      {
        // a tap. The second tap of two never hits the same spot, but a double click has to.
        mHoldTimer.stop();
        const bool second = mLastTap.isValid() && mLastTap.elapsed() < QApplication::doubleClickInterval() && distance( mLastTapPos, mStartPos ) < DOUBLE_TAP_DISTANCE;
        if ( second )
          mStartPos = mLastTapPos;
        mLastTapPos = mStartPos;
        mLastViewPos = mStartPos;
        if ( second )
          mLastTap.invalidate();
        else
          mLastTap.start();
        mState = State::Idle;
        // tools look at what is under the pointer while it moves, so arrive before pressing
        sendMouse( viewport, mStartPos, Qt::NoButton, Qt::NoButton, QEvent::MouseMove );
        sendMouse( viewport, mStartPos, Qt::LeftButton, Qt::LeftButton, QEvent::MouseButtonPress );
        sendMouse( viewport, mStartPos, Qt::LeftButton, Qt::NoButton, QEvent::MouseButtonRelease );
      }
      else if ( distance( mStartPos, mCurrentPos ) > MOVE_DISTANCE )
      {
        mHoldTimer.stop();
        mState = State::Dragging;
        sendMouse( viewport, mStartPos, Qt::NoButton, Qt::NoButton, QEvent::MouseMove );
        sendMouse( viewport, mStartPos, Qt::LeftButton, Qt::LeftButton, QEvent::MouseButtonPress );
        sendMouse( viewport, mCurrentPos, Qt::NoButton, Qt::LeftButton, QEvent::MouseMove );
      }
      break;

    case State::Dragging:
      if ( down.isEmpty() )
      {
        mState = State::Idle;
        mLastViewPos = mCurrentPos;
        sendMouse( viewport, mCurrentPos, Qt::LeftButton, Qt::NoButton, QEvent::MouseButtonRelease );
      }
      else
        sendMouse( viewport, mCurrentPos, Qt::NoButton, Qt::LeftButton, QEvent::MouseMove );
      break;

    case State::Pinching:
      if ( down.size() >= 2 )
      {
        mPinchCenter = ( down.at( 0 ) + down.at( 1 ) ) / 2;
        mPinchScale = std::clamp( distance( down.at( 0 ), down.at( 1 ) ) / mPinchDistance, 0.05, 20.0 );
        if ( mPreview )
          mPreview->setView( QTransform::fromTranslate( mPinchCenter.x(), mPinchCenter.y() ).scale( mPinchScale, mPinchScale ).translate( -mPinchStart.x(), -mPinchStart.y() ) );
      }
      else
      {
        mState = down.isEmpty() ? State::Idle : State::Finished;
        finishPinch();
      }
      break;

    case State::Idle:
    case State::Scrolling:
    case State::Finished:
      if ( down.isEmpty() )
        mState = State::Idle;
      break;
  }
  return true;
}

void QgsTouchMode::finishPinch()
{
  QgsMapCanvas *canvas = qobject_cast<QgsMapCanvas *>( mView );
  double scale = mPinchScale;
  const QPointF shift = mPinchCenter - mPinchStart;

  // both fingers down and up again without going anywhere: zoom out, as the canvas always did
  if ( mPressed.elapsed() < 400 && std::fabs( scale - 1 ) < 0.03 && std::hypot( shift.x(), shift.y() ) < MOVE_DISTANCE )
    scale = 0.5;

  if ( canvas )
  {
    // keep the place that was between the fingers between the fingers
    const QgsMapToPixel *mapToPixel = canvas->getCoordinateTransform();
    const QgsPointXY from = mapToPixel->toMapCoordinates( mPinchStart.x(), mPinchStart.y() );
    const QgsPointXY to = mapToPixel->toMapCoordinates( mPinchCenter.x(), mPinchCenter.y() );
    QgsRectangle extent = canvas->mapSettings().extent();
    extent.scale( 1 / scale, &from );
    extent += QgsVector( ( from.x() - to.x() ) / scale, ( from.y() - to.y() ) / scale );
    canvas->setExtent( extent, true );
    canvas->refresh();
  }
  else if ( QgsPlotCanvas *plot = qobject_cast<QgsPlotCanvas *>( mView ) )
  {
    // a plot scales around its middle, so move the fingers' place there and back
    const QPointF middle = QRectF( plot->viewport()->rect() ).center();
    const QPointF moved = middle + ( mPinchStart - middle ) * scale;
    plot->scalePlot( scale );
    plot->panContentsBy( mPinchCenter.x() - moved.x(), mPinchCenter.y() - moved.y() );
  }
  else if ( mView )
  {
    const QPointF place = mView->mapToScene( mPinchStart.toPoint() );
    if ( QgsLayoutView *layout = qobject_cast<QgsLayoutView *>( mView ) )
      layout->scaleSafe( scale );
    else
    {
      const double newScale = std::clamp( mView->transform().m11() * scale, 0.05, 50.0 );
      mView->setTransform( QTransform::fromScale( newScale, newScale ) );
    }
    const QPointF off = mView->mapFromScene( place ) - mPinchCenter;
    mView->horizontalScrollBar()->setValue( mView->horizontalScrollBar()->value() + static_cast<int>( off.x() ) );
    mView->verticalScrollBar()->setValue( mView->verticalScrollBar()->value() + static_cast<int>( off.y() ) );
  }
  delete mPreview;
}

//
// One finger on any other widget
//

bool QgsTouchMode::widgetMouseEvent( QWidget *widget, QMouseEvent *event )
{
  const QPointF global = event->globalPosition();
  const auto toScroller = [this, &global]( QScroller::Input input ) {
    if ( mArea )
      QScroller::scroller( mArea->viewport() )->handleInput( input, mArea->viewport()->mapFromGlobal( global ), mClock.elapsed() );
  };

  switch ( event->type() )
  {
    case QEvent::MouseButtonPress:
    case QEvent::MouseButtonDblClick:
    {
      mHoldTimer.stop();
      mState = State::Idle;
      if ( event->button() != Qt::LeftButton || isHandle( widget ) || zoomableView( widget ) )
        return false;

      mArea = scrollAreaFor( widget );
      mIsButton = qobject_cast<QAbstractButton *>( widget ) || qobject_cast<QComboBox *>( widget ) || qobject_cast<QAbstractSpinBox *>( widget );
      if ( !mArea && mIsButton )
        return false;

      mWidget = widget;
      mPress = std::make_unique<QMouseEvent>( event->type(), event->position(), event->scenePosition(), global, event->button(), event->buttons(), modifiers(), Qt::MouseEventSynthesizedByQt, event->pointingDevice() );
      mPressed.start();
      mState = State::Pending;
      mHoldTimer.start( mIsButton ? DRAG_DELAY : HOLD_DELAY );
      if ( mArea )
      {
        QScroller *scroller = QScroller::scroller( mArea->viewport() );
        mStoppedScrolling = scroller->state() == QScroller::Scrolling;
        QScrollerProperties properties = scroller->scrollerProperties();
        properties.setScrollMetric( QScrollerProperties::DragStartDistance, 0.0005 );
        properties.setScrollMetric( QScrollerProperties::VerticalOvershootPolicy, QScrollerProperties::OvershootAlwaysOff );
        properties.setScrollMetric( QScrollerProperties::HorizontalOvershootPolicy, QScrollerProperties::OvershootAlwaysOff );
        scroller->setScrollerProperties( properties );
        toScroller( QScroller::InputPress );
      }
      else
        mStoppedScrolling = false;
      return true;
    }

    case QEvent::MouseMove:
      switch ( mState )
      {
        case State::Pending:
          if ( distance( mPress->globalPosition(), global ) <= MOVE_DISTANCE )
            return true;
          mHoldTimer.stop();
          if ( mArea && mPressed.elapsed() < DRAG_DELAY )
          {
            mState = State::Scrolling;
            toScroller( QScroller::InputMove );
            return true;
          }
          toScroller( QScroller::InputRelease );
          deliverPress();
          return false;

        case State::Scrolling:
          toScroller( QScroller::InputMove );
          return true;

        case State::Finished:
          return true;

        default:
          return false;
      }

    case QEvent::MouseButtonRelease:
    {
      mHoldTimer.stop();
      const State state = mState;
      mState = State::Idle;
      switch ( state )
      {
        case State::Pending:
        {
          toScroller( QScroller::InputRelease );
          // tapping a list that is still rolling only stops it
          if ( mStoppedScrolling )
            return true;
          const QPointer<QWidget> target = mWidget;   // the press may open a dialog, where other widgets are touched
          const QPointF scene = event->scenePosition();
          const QPointingDevice *device = event->pointingDevice();
          deliverPress();
          mState = State::Idle;
          if ( target )
          {
            QMouseEvent release( QEvent::MouseButtonRelease, target->mapFromGlobal( global ), scene, global, Qt::LeftButton, Qt::NoButton, modifiers(), Qt::MouseEventSynthesizedByQt, device );
            resend( target, &release );
          }
          return true;
        }

        case State::Scrolling:
          toScroller( QScroller::InputRelease );
          return true;

        case State::Finished:
          return true;

        default:
          return false;
      }
    }

    default:
      return false;
  }
}

void QgsTouchMode::deliverPress()
{
  mState = State::Dragging;
  if ( !mWidget || !mPress )
    return;
  const std::unique_ptr<QMouseEvent> press = std::move( mPress );
  resend( mWidget, press.get() );
}

void QgsTouchMode::resend( QWidget *widget, QEvent *event )
{
  const int before = mResendLevel;
  mResendLevel = QThread::currentThread()->loopLevel();
  QCoreApplication::sendEvent( widget, event );
  mResendLevel = before;
}

void QgsTouchMode::holdTimeout()
{
  if ( mState != State::Pending )
    return;

  if ( mView && mView == mLastView && !mPress )
  {
    mState = State::Finished;
    mLastViewPos = mStartPos;
    rightClick( mView->viewport(), mView->viewport()->mapToGlobal( mStartPos ) );
    return;
  }

  if ( mArea )
    QScroller::scroller( mArea->viewport() )->handleInput( QScroller::InputRelease, mArea->viewport()->mapFromGlobal( mPress->globalPosition() ), mClock.elapsed() );
  if ( mIsButton )
    deliverPress(); // held down, for the menu behind a tool button or to keep a spin box counting
  else if ( mWidget )
  {
    mState = State::Finished;
    const QPointF global = mPress->globalPosition();
    mPress.reset();
    rightClick( mWidget, global );
  }
}

//
// Sending
//

void QgsTouchMode::rightClick( QWidget *widget, const QPointF &globalPos )
{
  const QPointer<QWidget> target( widget );
  // a menu runs its own event loop inside the press, so the release has to be waiting already
  QTimer::singleShot( 0, this, [this, target, globalPos] {
    if ( target )
      sendMouse( target, target->mapFromGlobal( globalPos ), Qt::RightButton, Qt::NoButton, QEvent::MouseButtonRelease );
  } );
  sendMouse( widget, widget->mapFromGlobal( globalPos ), Qt::RightButton, Qt::RightButton, QEvent::MouseButtonPress );
}

void QgsTouchMode::sendMouse( QWidget *widget, const QPointF &pos, Qt::MouseButton button, Qt::MouseButtons buttons, QEvent::Type type )
{
  QWidget *window = widget->window();
  if ( window->windowHandle() )
    qt_handleMouseEvent( window->windowHandle(), widget->mapTo( window, pos ), widget->mapToGlobal( pos ), buttons, button, type, modifiers(), static_cast<int>( mClock.elapsed() ) );
}

void QgsTouchMode::sendKey( int key )
{
  QWidget *front = QApplication::activePopupWidget();
  if ( !front )
    front = QApplication::activeModalWidget();
  if ( !front && mLastView && mLastView->isVisible() && mLastView->window() == QApplication::activeWindow() )
  {
    front = mLastView->window();
    mLastView->setFocus();
  }
  if ( !front )
    front = QApplication::activeWindow();
  if ( !front || !front->window()->windowHandle() )
    return;
  QWindow *window = front->window()->windowHandle();
  qt_handleKeyEvent( window, QEvent::KeyPress, key, Qt::NoModifier, QString(), false, 1 );
  qt_handleKeyEvent( window, QEvent::KeyRelease, key, Qt::NoModifier, QString(), false, 1 );
}

//
// Sizes
//

int QgsTouchMode::pixelMetric( QStyle::PixelMetric metric, int value )
{
  switch ( metric )
  {
    case QStyle::PM_SplitterWidth:
    case QStyle::PM_DockWidgetSeparatorExtent:
      return std::max( value, 12 );
    case QStyle::PM_ToolBarHandleExtent:
      return std::max( value, 16 );
    case QStyle::PM_ScrollBarExtent:
      return std::max( value, 18 );
    case QStyle::PM_ScrollBarSliderMin:
      return std::max( value, 48 );
    case QStyle::PM_IndicatorWidth:
    case QStyle::PM_IndicatorHeight:
    case QStyle::PM_ExclusiveIndicatorWidth:
    case QStyle::PM_ExclusiveIndicatorHeight:
    case QStyle::PM_TabCloseIndicatorWidth:
    case QStyle::PM_TabCloseIndicatorHeight:
    case QStyle::PM_MenuButtonIndicator:
      return std::max( value, 22 );
    case QStyle::PM_TreeViewIndentation:
      return std::max( value, 26 );
    // icons in trees, lists, menus and panel titles, which are small next to the text on a tablet
    case QStyle::PM_SmallIconSize:
    case QStyle::PM_ListViewIconSize:
    case QStyle::PM_TitleBarButtonIconSize:
      return std::max( value, 22 );
    case QStyle::PM_DockWidgetTitleBarButtonMargin:
      return std::max( value, 5 );
    case QStyle::PM_SliderThickness:
    case QStyle::PM_SliderControlThickness:
    case QStyle::PM_SliderLength:
    case QStyle::PM_ToolBarExtensionExtent:
      return std::max( value, 28 );
    case QStyle::PM_HeaderDefaultSectionSizeVertical:
      return std::max( value, 34 );
    // Qt goes by the screen's density here, and Android's leaves a table column too narrow for a date
    case QStyle::PM_HeaderDefaultSectionSizeHorizontal:
      return std::max( value, 130 );
    default:
      return value;
  }
}

QSize QgsTouchMode::sizeFromContents( QStyle::ContentsType type, const QStyleOption *option, const QSize &size, const QWidget *widget )
{
  int height = 0;
  int width = 0;
  switch ( type )
  {
    case QStyle::CT_MenuItem:
    {
      const QStyleOptionMenuItem *item = qstyleoption_cast<const QStyleOptionMenuItem *>( option );
      if ( !item || item->menuItemType != QStyleOptionMenuItem::Separator )
        height = 38;
      break;
    }
    case QStyle::CT_MenuBarItem:
    case QStyle::CT_TabBarTab:
      height = 38;
      break;
    case QStyle::CT_PushButton:
    case QStyle::CT_ComboBox:
    case QStyle::CT_SpinBox:
      height = 36;
      break;
    case QStyle::CT_ItemViewItem:
    case QStyle::CT_HeaderSection:
    case QStyle::CT_LineEdit:
      height = 34;
      break;
    case QStyle::CT_CheckBox:
    case QStyle::CT_RadioButton:
      height = 30;
      break;
    case QStyle::CT_ToolButton:
      width = height = widget && qobject_cast<QToolBar *>( widget->parentWidget() ) ? 42 : 34;
      break;
    default:
      break;
  }
  return size.expandedTo( QSize( width, height ) );
}
