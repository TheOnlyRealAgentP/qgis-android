#pragma once
#include <QVariant>
struct QgsSettings { QVariant value( const QString &, const QVariant & ) { return true; } void setValue( const QString &, const QVariant & ) {} };
