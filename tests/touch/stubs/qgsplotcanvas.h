#pragma once
#include <QGraphicsView>
class QgsPlotCanvas : public QGraphicsView
{
    Q_OBJECT
  public:
    void scalePlot( double ) {}
    void panContentsBy( double, double ) {}
};
