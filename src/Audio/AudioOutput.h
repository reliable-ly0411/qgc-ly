/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

#pragma once

#include <QObject>
#include <QStringList>
#include <QTimer>
#include <QList>
#include <QLocale>
#include <QTextToSpeech>
#include <QVoice>

#include <optional>

#include "QGCToolbox.h"

class QGCApplication;
class XiaoxiaoAudio;

/// Text to Speech Interface
class AudioOutput : public QGCTool
{
    Q_OBJECT
public:
    AudioOutput(QGCApplication* app, QGCToolbox* toolbox);
    void setToolbox(QGCToolbox* toolbox) override;

    void sayLocalized(const QString& text, const QString& englishText, const QStringList &clipParts = {});
    static QStringList integerSpeechParts(int value);
    void sayArduPilotStatusText(const QString& text);

    static bool     getMillisecondString    (const QString& string, QString& match, int& number);
    static QString  fixTextMessageForAudio  (const QString& string);

public slots:
    /// Convert string to speech output and say it
    void            say                     (const QString& text);

private:
    struct Utterance {
        QString text;
        QString englishText;
        QStringList clipParts;
    };

    struct NativeVoice {
        QLocale locale;
        QVoice voice;
    };

    void _initSpeech();
    void _createSpeechEngine();
    void _queueSpeech(const QString& text, const QString& englishText, QStringList clipParts = {});
    void _speak(const Utterance& utterance);
    void _languageChanged();
    void _restoreOriginalVoice();
    bool _isMuted() const;
    bool _speechBusy() const;
    void _resumeSpeech();
    void _speakEnglish(const QString &text);
    static QString _fixTextMessageForAudio(const QString& string, bool translateUnits);

    QTextToSpeech*  _tts;
    QList<Utterance> _texts;
    QTimer _speechTimer;
    int _speechTimeoutMs = 0;
    XiaoxiaoAudio *_xiaoxiao = nullptr;
    QString _speechFallback;
    std::optional<NativeVoice> _originalNativeVoice;
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
    bool _probingSpeech = false;
    QString _pendingEnglish;
#endif
};

