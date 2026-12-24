#pragma once
#include <QPointF>
#include <QRectF>
struct QgsPointXY { double mx, my; double x() const { return mx; } double y() const { return my; } };
struct QgsVector { double x, y; QgsVector( double a, double b ) : x( a ), y( b ) {} };
//! x to the right, y up, like a map
struct QgsRectangle
{
  double x0, y0, x1, y1;
  void scale( double f, const QgsPointXY *c ) { x0 = c->mx + ( x0 - c->mx ) * f; x1 = c->mx + ( x1 - c->mx ) * f; y0 = c->my + ( y0 - c->my ) * f; y1 = c->my + ( y1 - c->my ) * f; }
  QgsRectangle &operator+=( QgsVector v ) { x0 += v.x; x1 += v.x; y0 += v.y; y1 += v.y; return *this; }
};
struct QgsMapToPixel
{
  QgsRectangle e; double w, h;
  QgsPointXY toMapCoordinates( double x, double y ) const { return { e.x0 + x / w * ( e.x1 - e.x0 ), e.y1 - y / h * ( e.y1 - e.y0 ) }; }
  QPointF toPixel( double x, double y ) const { return { ( x - e.x0 ) / ( e.x1 - e.x0 ) * w, ( e.y1 - y ) / ( e.y1 - e.y0 ) * h }; }
};
