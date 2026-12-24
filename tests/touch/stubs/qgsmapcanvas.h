#pragma once
#include "qgsmaptopixel.h"
#include <QContextMenuEvent>
#include <QGraphicsScene>
#include <QGraphicsView>
#include <QMouseEvent>
class QgsMapToolPan : public QObject
{
    Q_OBJECT
};
struct QgsMapSettings { QgsRectangle e; QgsRectangle extent() const { return e; } };
class QgsMapCanvas : public QGraphicsView
{
    Q_OBJECT
  public:
    QgsMapCanvas() { setScene( new QGraphicsScene( this ) ); }
    QObject *mapTool() { return tool; }
    const QgsMapToPixel *getCoordinateTransform() { m = { e, double( viewport()->width() ), double( viewport()->height() ) }; return &m; }
    QgsMapSettings mapSettings() const { return { e }; }
    void setExtent( const QgsRectangle &r, bool ) { e = r; ++extents; }
    void refresh() {}
    QObject *tool = nullptr;
    QgsRectangle e { 0, 0, 600, 400 };
    QgsMapToPixel m;
    int extents = 0;
    QStringList log;
    void add( const char *n, QMouseEvent *ev ) { log << QStringLiteral( "%1%2@%3,%4%5" ).arg( n ).arg( int( ev->button() ) ).arg( int( ev->position().x() ) ).arg( int( ev->position().y() ) ).arg( ev->modifiers() ? "+" : "" ); }
    void mousePressEvent( QMouseEvent *ev ) override { add( "press", ev ); }
    void mouseReleaseEvent( QMouseEvent *ev ) override { add( "release", ev ); }
    void mouseDoubleClickEvent( QMouseEvent *ev ) override { add( "double", ev ); }
};
