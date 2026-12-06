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
#include <QTimer>
#include <QList>
#include <QTextToSpeech>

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

    void sayLocalized(const QString& text, const QString& englishText);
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
    };

    void _queueSpeech(const QString& text, const QString& englishText);
    void _speak(const Utterance& utterance);
    bool _useSimplifiedChinese() const;
    bool _isMuted() const;
    bool _speechBusy() const;
    void _resumeSpeech();
    void _speakEnglish(const QString &text);
    static QString _fixTextMessageForAudio(const QString& string, bool translateUnits);

    QTextToSpeech*  _tts;
    QList<Utterance> _texts;
    QTimer _speechStartTimer;
    XiaoxiaoAudio *_xiaoxiao = nullptr;
    QString _speechFallback;
};

