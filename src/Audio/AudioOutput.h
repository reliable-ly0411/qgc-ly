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
#include <QLocale>
#include <QList>
#include <QVoice>
#include <QTextToSpeech>

#include "QGCToolbox.h"

class QGCApplication;

/// Text to Speech Interface
class AudioOutput : public QGCTool
{
    Q_OBJECT
public:
    AudioOutput(QGCApplication* app, QGCToolbox* toolbox);

    void sayLocalized(const QString& text, const QString& englishText);
    void sayArduPilotStatusText(const QString& text);

    static bool     getMillisecondString    (const QString& string, QString& match, int& number);
    static QString  fixTextMessageForAudio  (const QString& string);

public slots:
    /// Convert string to speech output and say it
    void            say                     (const QString& text);

private slots:
    void            _stateChanged           (QTextToSpeech::State state);

private:
    struct Utterance {
        QString text;
        QString englishText;
    };

    void _queueSpeech(const QString& text, const QString& englishText);
    void _speak(const Utterance& utterance);
    bool _useSimplifiedChinese() const;
    bool _setChineseSpeechLocale();
    bool _setSpeechLocale(QLocale::Language language, QLocale::Script script = QLocale::AnyScript);
    static QString _fixTextMessageForAudio(const QString& string, bool translateUnits);

    QTextToSpeech*  _tts;
    QList<Utterance> _texts;
    QTimer _speechStartTimer;
    bool _savedSpeechLocale = false;
    QLocale _originalSpeechLocale;
    QVoice _originalSpeechVoice;
};

