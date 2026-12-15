// Offline Qt Quick Test bridge for check_vehicle_message_copy.py --handler.
#include "StatusTextHandler.h"
#include <QtCore/QTranslator>
#include <QtQml/QQmlContext>
#include <QtQml/QQmlEngine>
#include <QtQuickTest/quicktest.h>

class History : public StatusTextHandler
{
    Q_OBJECT
    Q_PROPERTY(QString formattedMessages READ formattedMessages NOTIFY formattedMessagesChanged)

public:
    Q_INVOKABLE void clearMessages() { StatusTextHandler::clearMessages(); }
    Q_INVOKABLE void resetAllMessages() { StatusTextHandler::resetAllMessages(); }

    Q_INVOKABLE void add(const QString &text, const QString &description, bool warning)
    {
        handleHTMLEscapedTextMessage(MAV_COMP_ID_USER1, warning ? MAV_SEVERITY_WARNING : MAV_SEVERITY_INFO,
                                     text.toHtmlEscaped(), description);
    }

    Q_INVOKABLE bool hasOriginal(const QString &text) const
    {
        return !messages().isEmpty() && messages().last()->getText() == text.toHtmlEscaped();
    }

    Q_INVOKABLE bool language(const QString &locale)
    {
        QCoreApplication::removeTranslator(&_translator);
        if (!locale.isEmpty() && (!_translator.load(locale + ".qm") || !QCoreApplication::installTranslator(&_translator))) {
            return false;
        }
        setEnhancedSimplifiedChinese(locale == "enhanced_zh_CN");
        emit formattedMessagesChanged();
        return true;
    }

signals:
    void formattedMessagesChanged();

private:
    QTranslator _translator;
};

class Setup : public QObject
{
    Q_OBJECT
public slots:
    void qmlEngineAvailable(QQmlEngine *engine)
    {
        auto *history = new History;
        history->setParent(engine);
        engine->rootContext()->setContextProperty("handler", history);
    }
};

QUICK_TEST_MAIN_WITH_SETUP(messages, Setup)
#include "runner.moc"
