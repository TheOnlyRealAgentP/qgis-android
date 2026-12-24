#pragma once
#include <QIcon>
struct QgsApplication
{
    static QIcon getThemeIcon( const QString & ) { return QIcon(); }
};
