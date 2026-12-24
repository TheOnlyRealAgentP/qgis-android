#pragma once
#include <QGraphicsView>
class QgsLayoutView : public QGraphicsView
{
    Q_OBJECT
  public:
    void scaleSafe( double s ) { scale( s, s ); }
};
