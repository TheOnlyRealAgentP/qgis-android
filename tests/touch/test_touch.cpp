#include "qgsmapcanvas.h"
#include "qgstouchmode.h"

#include <QToolBar>
#include <QDockWidget>
#include <QInputMethod>
#include <QMainWindow>
#include <QCheckBox>
#include <QDialog>
#include <QVBoxLayout>
#include <QLabel>
#include <QToolButton>
#include <QFormLayout>
#include <QLineEdit>
#include <QMenu>
#include <QScrollArea>
#include <QScrollBar>
#include <QScroller>
#include <QSignalSpy>
#include <QSpinBox>
#include <QSplitter>
#include <QDockWidget>
#include <QMainWindow>
#include <QTest>
#include <QTreeWidget>

class TestTouch : public QObject
{
    Q_OBJECT
    QPointingDevice *finger = QTest::createTouchDevice();

    void swipe( QWidget *w, QPoint from, QPoint to, int holdFirst = 0 )
    {
      QTest::touchEvent( w, finger ).press( 0, from );
      if ( holdFirst )
        QTest::qWait( holdFirst );
      for ( int i = 1; i <= 8; ++i )
      {
        QTest::qWait( 8 );
        QTest::touchEvent( w, finger ).move( 0, from + ( to - from ) * i / 8 );
      }
      QTest::touchEvent( w, finger ).release( 0, to );
    }
    void tap( QWidget *w, QPoint p, int hold = 20 )
    {
      QTest::touchEvent( w, finger ).press( 0, p );
      QTest::qWait( hold );
      QTest::touchEvent( w, finger ).release( 0, p );
      QTest::qWait( 10 );
    }
    static void fill( QTreeWidget &tree )
    {
      tree.setColumnCount( 1 );
      for ( int i = 0; i < 200; ++i )
        new QTreeWidgetItem( &tree, { QStringLiteral( "Layer %1" ).arg( i ) } );
      tree.resize( 300, 400 );
      tree.show();
      QVERIFY( QTest::qWaitForWindowExposed( &tree ) );
    }

  private slots:
    void initTestCase() { QgsTouchMode::instance(); }

    void swipeScrollsAndDoesNotSelect()
    {
      QTreeWidget tree;
      fill( tree );
      swipe( tree.viewport(), { 100, 300 }, { 100, 100 } );
      QVERIFY2( tree.verticalScrollBar()->value() > 100, qPrintable( QString::number( tree.verticalScrollBar()->value() ) ) );
      QVERIFY( tree.selectedItems().isEmpty() );
    }
    void tapSelects()
    {
      QTreeWidget tree;
      fill( tree );
      QSignalSpy clicked( &tree, &QTreeWidget::itemClicked );
      const QRect r = tree.visualItemRect( tree.topLevelItem( 3 ) );
      tap( tree.viewport(), r.center() );
      QCOMPARE( tree.selectedItems().value( 0 ), tree.topLevelItem( 3 ) );
      QCOMPARE( clicked.count(), 1 );
    }
    void doubleTapOpens()
    {
      QTreeWidget tree;
      fill( tree );
      QSignalSpy twice( &tree, &QTreeWidget::itemDoubleClicked );
      const QPoint p = tree.visualItemRect( tree.topLevelItem( 3 ) ).center();
      tap( tree.viewport(), p );
      tap( tree.viewport(), p );
      QCOMPARE( twice.count(), 1 );
    }
    void holdThenMoveDrags()
    {
      QTreeWidget tree;
      fill( tree );
      tree.setSelectionMode( QAbstractItemView::ExtendedSelection );
      swipe( tree.viewport(), tree.visualItemRect( tree.topLevelItem( 1 ) ).center(), tree.visualItemRect( tree.topLevelItem( 5 ) ).center(), 350 );
      QCOMPARE( tree.verticalScrollBar()->value(), 0 );
      QCOMPARE( tree.selectedItems().size(), 5 );
    }
    void longPressOpensTheMenuOnce()
    {
      QTreeWidget tree;
      fill( tree );
      tree.setContextMenuPolicy( Qt::CustomContextMenu );
      int asked = 0;
      bool chosen = false;
      connect( &tree, &QWidget::customContextMenuRequested, &tree, [&]( QPoint p ) {
        ++asked;
        QMenu menu;
        connect( menu.addAction( "Zoom to Layer" ), &QAction::triggered, [&] { chosen = true; } );
        QTimer::singleShot( 300, &menu, &QMenu::close );
        menu.exec( tree.viewport()->mapToGlobal( p ) );
      } );
      tap( tree.viewport(), tree.visualItemRect( tree.topLevelItem( 2 ) ).center(), 700 );
      QCOMPARE( asked, 1 );
      QVERIFY( !chosen );
      QCOMPARE( tree.currentItem(), tree.topLevelItem( 2 ) );
      // and the next tap is an ordinary one again
      tap( tree.viewport(), tree.visualItemRect( tree.topLevelItem( 6 ) ).center() );
      QCOMPARE( tree.currentItem(), tree.topLevelItem( 6 ) );
    }
    void dialogOpenedByATapIsTouchableToo()
    {
      QTreeWidget layers;
      fill( layers );
      int scrolled = -1;
      connect( &layers, &QTreeWidget::itemDoubleClicked, &layers, [&] {
        QDialog dialog;
        QTreeWidget *tree = new QTreeWidget( &dialog );
        ( new QVBoxLayout( &dialog ) )->addWidget( tree );
        dialog.resize( 300, 420 );
        dialog.move( layers.frameGeometry().topRight() + QPoint( 50, 0 ) ); // touches go to the window at that place
        QTimer::singleShot( 0, &dialog, [&] {
          fill( *tree );
          swipe( tree->viewport(), { 100, 300 }, { 100, 100 } );
          scrolled = tree->verticalScrollBar()->value();
          dialog.accept();
        } );
        dialog.exec();
      } );
      const QPoint p = layers.visualItemRect( layers.topLevelItem( 3 ) ).center();
      tap( layers.viewport(), p );
      tap( layers.viewport(), p );
      QVERIFY2( scrolled > 100, qPrintable( QString::number( scrolled ) ) );
      // and the list behind it works as before
      swipe( layers.viewport(), { 100, 300 }, { 100, 100 } );
      QVERIFY( layers.verticalScrollBar()->value() > 100 );
    }
    void dialogsGetATitleBar()
    {
      qputenv( "QGIS_TOUCH_TITLE_BARS", "1" );
      QDialog dialog;
      dialog.setWindowTitle( QStringLiteral( "Layer Properties[*]" ) );
      QCheckBox *box = new QCheckBox( QStringLiteral( "on" ) );
      ( new QVBoxLayout( &dialog ) )->addWidget( box );
      dialog.move( 100, 100 );
      dialog.show();
      QVERIFY( QTest::qWaitForWindowExposed( &dialog ) );
      QWidget *bar = dialog.findChild<QWidget *>( QStringLiteral( "mTouchTitleBar" ) );
      QVERIFY( bar );
      QCOMPARE( bar->findChild<QLabel *>()->text(), QStringLiteral( "Layer Properties" ) );
      QVERIFY( box->geometry().top() >= bar->height() );
      QCOMPARE( bar->width(), dialog.width() );
      const QSize size = dialog.size();
      const QPoint before = dialog.pos();
      swipe( bar, { 20, 10 }, { 80, 50 } );
      QVERIFY2( ( dialog.pos() - before ).manhattanLength() > 40, qPrintable( QStringLiteral( "%1 %2" ).arg( dialog.x() ).arg( dialog.y() ) ) );
      dialog.hide();
      dialog.show(); // opening it again adds nothing
      QCOMPARE( dialog.size(), size );
      QCOMPARE( dialog.findChildren<QWidget *>( QStringLiteral( "mTouchTitleBar" ) ).size(), 1 );
      QToolButton *close = bar->findChild<QToolButton *>();
      tap( close, close->rect().center() );
      QVERIFY( !dialog.isVisible() );
      qunsetenv( "QGIS_TOUCH_TITLE_BARS" );
    }
    void oldSizeOfADialogStillFits()
    {
      // QGIS restores the size and place a dialog had last time while it is being shown
      struct Restore : public QObject
      {
          bool eventFilter( QObject *o, QEvent *e ) override
          {
            if ( e->type() == QEvent::Show )
              static_cast<QWidget *>( o )->setGeometry( 1500, 900, 5000, 300 );
            return false;
          }
      } restore;
      QDialog dialog( nullptr, Qt::FramelessWindowHint );      // Android draws no frames
      ( new QVBoxLayout( &dialog ) )->addWidget( new QLabel( QStringLiteral( "text" ) ) );
      dialog.installEventFilter( &restore );
      dialog.show();
      QVERIFY( QTest::qWaitForWindowExposed( &dialog ) );
      QTest::qWait( 50 );
      const QRect available = dialog.screen()->availableGeometry();
      QVERIFY2( available.contains( dialog.geometry() ), qPrintable( QStringLiteral( "%1 %2 %3 %4" ).arg( dialog.x() ).arg( dialog.y() ).arg( dialog.width() ).arg( dialog.height() ) ) );
    }
    void windowFitsAboveTheKeyboard()
    {
      // panels that together want more height than the on-screen keyboard leaves
      QMainWindow window;
      window.setCentralWidget( new QWidget );
      window.centralWidget()->setMinimumHeight( 100 );
      for ( int i = 0; i < 2; ++i )
      {
        QDockWidget *panel = new QDockWidget;
        QWidget *tree = new QWidget;
        tree->setMinimumSize( 200, 250 );
        panel->setWidget( tree );
        window.addDockWidget( Qt::LeftDockWidgetArea, panel );
      }
      QDockWidget *console = new QDockWidget;
      QWidget *content = new QWidget;
      QLineEdit *input = new QLineEdit;
      QVBoxLayout *layout = new QVBoxLayout( content );
      layout->addWidget( new QWidget, 1 );
      layout->addWidget( input );
      console->setWidget( content );
      window.addDockWidget( Qt::BottomDockWidgetArea, console );
      window.addToolBar( Qt::RightToolBarArea, QgsTouchMode::instance()->createToolBar( &window ) );
      window.resize( 700, 800 );
      window.show();
      QVERIFY( QTest::qWaitForWindowExposed( &window ) );
      QVERIFY( window.minimumWidth() > 200 ); // until the keyboard comes the panels keep their size
      QVERIFY( window.minimumHeight() > 500 );
      emit QGuiApplication::inputMethod()->visibleChanged();
      QCOMPARE( window.height(), 800 );
      QVERIFY( window.minimumWidth() > 200 );
      window.resize( 700, 400 );
      QCoreApplication::processEvents();
      QCOMPARE( window.height(), 400 );
      QVERIFY2( input->mapTo( &window, QPoint( 0, input->height() ) ).y() <= 400, qPrintable( QString::number( input->mapTo( &window, QPoint( 0, input->height() ) ).y() ) ) );
      QVERIFY( input->height() >= 20 );
    }
    void mouseIsLeftAlone()
    {
      QTreeWidget tree;
      fill( tree );
      tree.setSelectionMode( QAbstractItemView::ExtendedSelection );
      const QPoint a = tree.visualItemRect( tree.topLevelItem( 1 ) ).center(), b = tree.visualItemRect( tree.topLevelItem( 5 ) ).center();
      QTest::mousePress( tree.viewport(), Qt::LeftButton, {}, a );
      QTest::mouseMove( tree.viewport(), b );
      QTest::mouseRelease( tree.viewport(), Qt::LeftButton, {}, b );
      QCOMPARE( tree.verticalScrollBar()->value(), 0 );
      QVERIFY( tree.selectedItems().size() > 1 );
    }
    void panelFullOfControls()
    {
      QScrollArea area;
      QWidget *panel = new QWidget;
      QFormLayout *form = new QFormLayout( panel );
      QCheckBox *box = nullptr;
      QSpinBox *spin = nullptr;
      for ( int i = 0; i < 40; ++i )
      {
        form->addRow( "On", box = new QCheckBox( "Visible" ) );
        form->addRow( "Size", spin = new QSpinBox );
      }
      area.setWidget( panel );
      area.resize( 300, 400 );
      area.show();
      QVERIFY( QTest::qWaitForWindowExposed( &area ) );
      QCheckBox *first = panel->findChild<QCheckBox *>();
      tap( first, QPoint( 10, first->height() / 2 ) );
      QVERIFY( first->isChecked() );
      // a swipe that starts on a check box scrolls and doesn't tick it
      const int before = area.verticalScrollBar()->value();
      QCheckBox *third = panel->findChildren<QCheckBox *>().at( 4 );
      swipe( third, { 10, 5 }, { 10, -150 } );
      QVERIFY( area.verticalScrollBar()->value() > before + 80 );
      QVERIFY( !third->isChecked() );
    }

    // the border is thin: a finger beside it moves it across, and still scrolls the list along it
    void fingerBesideABorderMovesIt()
    {
      QSplitter splitter( Qt::Horizontal );
      QTreeWidget *left = new QTreeWidget, *right = new QTreeWidget;
      for ( QTreeWidget *tree : { left, right } )
      {
        for ( int i = 0; i < 200; ++i )
          new QTreeWidgetItem( tree, { QStringLiteral( "Layer %1" ).arg( i ) } );
        splitter.addWidget( tree );
      }
      splitter.resize( 600, 400 );
      splitter.show();
      QVERIFY( QTest::qWaitForWindowExposed( &splitter ) );
      const int before = left->width();
      // from the window: the list itself moves with its border
      const QPoint edge = right->viewport()->mapTo( &splitter, QPoint( 4, 200 ) );
      swipe( &splitter, edge, edge + QPoint( 80, 5 ) );
      QVERIFY2( std::abs( left->width() - before - 80 ) <= 2, qPrintable( QString::number( left->width() - before ) ) );
      QCOMPARE( right->verticalScrollBar()->value(), 0 );
      const int now = left->width();
      swipe( right->viewport(), { 4, 300 }, { 8, 100 } );
      QCOMPARE( left->width(), now );
      QVERIFY( right->verticalScrollBar()->value() > 80 );
      swipe( right->viewport(), { 60, 300 }, { 160, 300 } );      // further away it is nobody's border
      QCOMPARE( left->width(), now );
      right->verticalScrollBar()->setValue( 0 );
      QTest::qWait( 700 );
      tap( right->viewport(), QPoint( 4, right->visualItemRect( right->topLevelItem( 2 ) ).center().y() ) );
      QVERIFY( right->topLevelItem( 2 )->isSelected() );
      QCOMPARE( left->width(), now );
    }
    void fingerBesideAPanelMovesItsBorder()
    {
      QMainWindow window;
      window.setCentralWidget( new QWidget );
      QDockWidget *upper = new QDockWidget( "Browser" ), *lower = new QDockWidget( "Layers" );
      for ( QDockWidget *dock : { upper, lower } )
      {
        dock->setWidget( new QTreeWidget );
        window.addDockWidget( Qt::LeftDockWidgetArea, dock );
      }
      window.resize( 800, 600 );
      window.show();
      QVERIFY( QTest::qWaitForWindowExposed( &window ) );
      const int width = upper->width(), height = upper->height();
      QWidget *list = static_cast<QTreeWidget *>( upper->widget() )->viewport();
      swipe( list, { list->width() - 3, 80 }, { list->width() + 57, 84 } );
      QVERIFY2( std::abs( upper->width() - width - 60 ) <= 2, qPrintable( QString::number( upper->width() - width ) ) );
      swipe( list, { 60, list->height() - 3 }, { 62, list->height() - 63 } );
      QVERIFY2( std::abs( height - upper->height() - 60 ) <= 2, qPrintable( QString::number( height - upper->height() ) ) );
      // from the title of the lower panel: the border moves, the panel stays where it is
      const int now = upper->height();
      const QPoint title = lower->mapTo( &window, QPoint( 60, 3 ) );
      swipe( &window, title, title + QPoint( 2, 40 ) );
      QVERIFY2( std::abs( upper->height() - now - 40 ) <= 2, qPrintable( QString::number( upper->height() - now ) ) );
      QVERIFY( !lower->isFloating() );
    }

    void mapTapIsAClick()
    {
      QgsMapCanvas canvas;
      canvas.resize( 600, 400 );
      canvas.show();
      QVERIFY( QTest::qWaitForWindowExposed( &canvas ) );
      tap( canvas.viewport(), { 100, 120 } );
      QCOMPARE( canvas.log, QStringList( { "press1@100,120", "release1@100,120" } ) );
      // two taps close together are a double click, although a finger never hits the same spot twice
      QTest::qWait( 600 );
      canvas.log.clear();
      tap( canvas.viewport(), { 200, 200 } );
      tap( canvas.viewport(), { 215, 190 } );
      QCOMPARE( canvas.log, QStringList( { "press1@200,200", "release1@200,200", "double1@200,200", "release1@200,200" } ) );
    }
    void mapLongPressIsARightClick()
    {
      QgsMapCanvas canvas;
      canvas.resize( 600, 400 );
      canvas.show();
      QVERIFY( QTest::qWaitForWindowExposed( &canvas ) );
      tap( canvas.viewport(), { 300, 100 }, 700 );
      QCOMPARE( canvas.log, QStringList( { "press2@300,100", "release2@300,100" } ) );
    }
    void pinchKeepsThePlaceUnderTheFingers()
    {
      QgsMapCanvas canvas;
      canvas.resize( 600, 400 );
      canvas.show();
      QVERIFY( QTest::qWaitForWindowExposed( &canvas ) );
      const QgsPointXY place = canvas.getCoordinateTransform()->toMapCoordinates( 200, 150 );
      const double width = canvas.e.x1 - canvas.e.x0;
      QWidget *v = canvas.viewport();
      QTest::touchEvent( v, finger ).press( 0, QPoint( 150, 150 ) );
      QTest::touchEvent( v, finger ).move( 0, QPoint( 150, 150 ) ).press( 1, QPoint( 250, 150 ) );
      for ( int i = 1; i <= 10; ++i )
        QTest::touchEvent( v, finger ).move( 0, QPoint( 150 - 2 * i, 150 + 5 * i ) ).move( 1, QPoint( 250 + 8 * i, 150 + 5 * i ) );
      QTest::touchEvent( v, finger ).release( 0, QPoint( 130, 200 ) ).move( 1, QPoint( 330, 200 ) );
      QTest::touchEvent( v, finger ).release( 1, QPoint( 330, 200 ) );
      // twice as far apart, and the middle went from 200,150 to 230,200
      QCOMPARE( ( canvas.e.x1 - canvas.e.x0 ) * 2, width );
      const QPointF now = canvas.getCoordinateTransform()->toPixel( place.x(), place.y() );
      QVERIFY2( ( now - QPointF( 230, 200 ) ).manhattanLength() < 0.01, qPrintable( QStringLiteral( "%1 %2" ).arg( now.x() ).arg( now.y() ) ) );
      QCOMPARE( canvas.extents, 1 );
      QVERIFY2( canvas.log.isEmpty(), qPrintable( canvas.log.join( ' ' ) ) );
    }
    void twoFingerTapZoomsOut()
    {
      QgsMapCanvas canvas;
      canvas.resize( 600, 400 );
      canvas.show();
      QVERIFY( QTest::qWaitForWindowExposed( &canvas ) );
      QWidget *v = canvas.viewport();
      const double width = canvas.e.x1 - canvas.e.x0;
      QTest::touchEvent( v, finger ).press( 0, QPoint( 150, 150 ) ).press( 1, QPoint( 250, 150 ) );
      QTest::touchEvent( v, finger ).release( 0, QPoint( 150, 150 ) ).release( 1, QPoint( 250, 150 ) );
      QCOMPARE( canvas.e.x1 - canvas.e.x0, 2 * width );
      QVERIFY( canvas.log.isEmpty() );
    }
    void oneFingerDragBelongsToTheTool()
    {
      QgsMapCanvas canvas;
      canvas.resize( 600, 400 );
      canvas.show();
      QVERIFY( QTest::qWaitForWindowExposed( &canvas ) );
      swipe( canvas.viewport(), { 100, 100 }, { 300, 200 } );
      QCOMPARE( canvas.log, QStringList( { "press1@100,100", "release1@300,200" } ) );
      QCOMPARE( canvas.extents, 0 );
    }
};

QTEST_MAIN( TestTouch )
#include "test_touch.moc"
