/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

#include <QApplication>
#include <QDebug>
#include <QRegularExpression>

#include <algorithm>

#include "AudioOutput.h"
#include "QGCApplication.h"
#include "QGC.h"
#include "SettingsManager.h"

AudioOutput::AudioOutput(QGCApplication* app, QGCToolbox* toolbox)
    : QGCTool   (app, toolbox)
    , _tts      (nullptr)
{
    if (qgcApp()->runningUnitTests()) {
        // Cloud based unit tests don't have speech capabilty. If you try to crank up
        // speech engine it will pop a qWarning which prevents usage of QT_FATAL_WARNINGS
        return;
    }

    _tts = new QTextToSpeech(this);

    //-- Force TTS engine to English as all incoming messages from the autopilot
    //   are in English and not localized.
#ifdef Q_OS_LINUX
    _tts->setLocale(QLocale("en_US"));
#endif
    connect(_tts, &QTextToSpeech::stateChanged, this, &AudioOutput::_stateChanged);
    // Some Qt 5 backends acknowledge say() asynchronously and may never signal a failed start.
    _speechStartTimer.setSingleShot(true);
    _speechStartTimer.setInterval(3000);
    connect(&_speechStartTimer, &QTimer::timeout, this, [this] { _stateChanged(_tts->state()); });
}

void AudioOutput::say(const QString& text)
{
    _queueSpeech(text, QString());
}

void AudioOutput::sayLocalized(const QString& text, const QString& englishText)
{
    _queueSpeech(text, englishText);
}

void AudioOutput::sayArduPilotStatusText(const QString& text)
{
    if (_useSimplifiedChinese()) {
        static const QRegularExpression pattern(QStringLiteral(
            "^(PreArm|Arm): (Safety Switch|GPS positions differ by +([0-9]+)\\.([0-9])m)\\z"));
        const auto match = pattern.match(text);
        if (match.hasMatch()) {
            const char* checkKey = match.captured(1) == QStringLiteral("PreArm")
                ? QT_TR_NOOP("Pre-arm check") : QT_TR_NOOP("Arming check");
            const QString check = tr(checkKey);
            const bool safetySwitch = match.captured(2) == QStringLiteral("Safety Switch");
            const char* detailKey = safetySwitch ? QT_TR_NOOP("%1: Safety switch engaged")
                : QT_TR_NOOP("%1: GPS positions differ by %2 meters");
            const QString detail = tr(detailKey);
            if (check != QString::fromLatin1(checkKey) && detail != QString::fromLatin1(detailKey)) {
                if (safetySwitch) {
                    sayLocalized(detail.arg(check), text);
                } else {
                    const QString digits = QStringLiteral("零一二三四五六七八九");
                    const QString distance = match.captured(3) + QStringLiteral("点") + digits.at(match.captured(4).toInt());
                    sayLocalized(detail.arg(check, distance), text);
                }
                return;
            }
        }
    }
    say(text);
}

bool AudioOutput::_useSimplifiedChinese() const
{
    const QLocale locale = qgcApp()->getCurrentLanguage();
    return locale.language() == QLocale::Chinese && locale.script() == QLocale::SimplifiedHanScript;
}

bool AudioOutput::_setChineseSpeechLocale()
{
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
    // eSpeak NG reports ISO 639-3 "cmn" through Speech Dispatcher. Qt groups it under C.
    const QString mandarinVoice = QStringLiteral("Chinese (Mandarin, latin as English)");
    if (_tts->voice().name() == mandarinVoice) {
        return true;
    }
#endif
    if (_setSpeechLocale(QLocale::Chinese, QLocale::SimplifiedHanScript)) {
        return true;
    }
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
    if (_setSpeechLocale(QLocale::C)) {
        const auto voices = _tts->availableVoices();
        const auto it = std::find_if(voices.cbegin(), voices.cend(), [&mandarinVoice](const QVoice &voice) {
            return voice.name() == mandarinVoice;
        });
        if (it != voices.cend()) {
            _tts->setVoice(*it);
            return _tts->voice() == *it;
        }
    }
#endif
    return false;
}

bool AudioOutput::_setSpeechLocale(QLocale::Language language, QLocale::Script script)
{
    const auto matches = [language, script](const QLocale& locale) {
        return locale.language() == language && (script == QLocale::AnyScript || locale.script() == script);
    };
    if (!matches(_tts->locale())) {
        const auto locales = _tts->availableLocales();
        const QLocale preferred(language, script, language == QLocale::Chinese ? QLocale::China : QLocale::UnitedStates);
        const auto it = std::find_if(locales.cbegin(), locales.cend(), matches);
        if (it != locales.cend()) {
            _tts->setLocale(locales.contains(preferred) ? preferred : *it);
        }
    }
    return matches(_tts->locale());
}

void AudioOutput::_queueSpeech(const QString& text, const QString& englishText)
{
    if (!_tts) {
        qDebug() << "say" << text;
        return;
    }
    if (qgcApp()->toolbox()->settingsManager()->appSettings()->audioMuted()->rawValue().toBool()) {
        return;
    }

    const bool chinese = _useSimplifiedChinese();
    const bool hasChineseText = chinese && !englishText.isNull() && std::any_of(text.cbegin(), text.cend(), [](QChar ch) {
        return ch.script() == QChar::Script_Han;
    });
    const QString& fallback = chinese && !englishText.isNull() ? englishText : text;
    const Utterance utterance {
        hasChineseText ? text : _fixTextMessageForAudio(fallback, !chinese),
        hasChineseText ? _fixTextMessageForAudio(englishText, false) : QString()
    };
    if (utterance.text.trimmed().isEmpty()) {
        return;
    }
    if (_tts->state() != QTextToSpeech::Ready || _speechStartTimer.isActive()) {
        const auto duplicate = std::find_if(_texts.cbegin(), _texts.cend(), [&utterance](const Utterance& pending) {
            return pending.text == utterance.text && pending.englishText == utterance.englishText;
        });
        if (duplicate == _texts.cend()) {
            // Keep the existing queue limit and discard the oldest pending utterance first.
            if (_texts.size() > 20) {
                _texts.removeFirst();
            }
            _texts.append(utterance);
        }
    } else {
        _speak(utterance);
    }
}

void AudioOutput::_speak(const Utterance&utterance)
{
    const bool chinese = _useSimplifiedChinese();
    if (chinese && !_savedSpeechLocale && _tts->state() == QTextToSpeech::Ready) {
        _originalSpeechLocale = _tts->locale();
        _originalSpeechVoice = _tts->voice();
        _savedSpeechLocale = true;
    }

    const bool localized = chinese && !utterance.englishText.isNull() && _setChineseSpeechLocale();
    if (!localized) {
        if (_savedSpeechLocale && (!chinese || _originalSpeechLocale.language() == QLocale::English)) {
            _tts->setLocale(_originalSpeechLocale);
            if (!_originalSpeechVoice.name().isEmpty()) {
                _tts->setVoice(_originalSpeechVoice);
            }
            _savedSpeechLocale = chinese;
        } else if (chinese) {
            _setSpeechLocale(QLocale::English);
        }
    }

    _speechStartTimer.start();
    _tts->say(localized || utterance.englishText.isNull() ? utterance.text : utterance.englishText);
}

void AudioOutput::_stateChanged(QTextToSpeech::State state)
{
    _speechStartTimer.stop();
    if (state == QTextToSpeech::Ready && !_texts.isEmpty()) {
        _speak(_texts.takeFirst());
    }
}

bool AudioOutput::getMillisecondString(const QString& string, QString& match, int& number) {
    static QRegularExpression re("([0-9]+ms)");
    QRegularExpressionMatchIterator i = re.globalMatch(string);
    while (i.hasNext()) {
        QRegularExpressionMatch qmatch = i.next();
        if (qmatch.hasMatch()) {
            match = qmatch.captured(0);
            number = qmatch.captured(0).replace("ms", "").toInt();
            return true;
        }
    }
    return false;
}

QString AudioOutput::fixTextMessageForAudio(const QString& string)
{
    return _fixTextMessageForAudio(string, true);
}

QString AudioOutput::_fixTextMessageForAudio(const QString& string, bool translateUnits)
{
    QString match;
    QString newNumber;
    QString result = string;

    //-- Look for codified terms
    if(result.contains("ERR ", Qt::CaseInsensitive)) {
        result.replace("ERR ", "error ", Qt::CaseInsensitive);
    }
    if(result.contains("ERR:", Qt::CaseInsensitive)) {
        result.replace("ERR:", "error.", Qt::CaseInsensitive);
    }
    if(result.contains("POSCTL", Qt::CaseInsensitive)) {
        result.replace("POSCTL", "Position Control", Qt::CaseInsensitive);
    }
    if(result.contains("ALTCTL", Qt::CaseInsensitive)) {
        result.replace("ALTCTL", "Altitude Control", Qt::CaseInsensitive);
    }
    if(result.contains("AUTO_RTL", Qt::CaseInsensitive)) {
        result.replace("AUTO_RTL", "auto Return To Launch", Qt::CaseInsensitive);
    } else if(result.contains("RTL", Qt::CaseInsensitive)) {
        result.replace("RTL", "Return To Launch", Qt::CaseInsensitive);
    }
    if(result.contains("ACCEL ", Qt::CaseInsensitive)) {
        result.replace("ACCEL ", "accelerometer ", Qt::CaseInsensitive);
    }
    if(result.contains("RC_MAP_MODE_SW", Qt::CaseInsensitive)) {
        result.replace("RC_MAP_MODE_SW", "RC mode switch", Qt::CaseInsensitive);
    }
    if(result.contains("REJ.", Qt::CaseInsensitive)) {
        result.replace("REJ.", "Rejected", Qt::CaseInsensitive);
    }
    if(result.contains("WP", Qt::CaseInsensitive)) {
        result.replace("WP", "way point", Qt::CaseInsensitive);
    }
    if(result.contains("CMD", Qt::CaseInsensitive)) {
        result.replace("CMD", "command", Qt::CaseInsensitive);
    }
    if(result.contains("COMPID", Qt::CaseInsensitive)) {
        result.replace("COMPID", "component eye dee", Qt::CaseInsensitive);
    }
    if(result.contains(" params ", Qt::CaseInsensitive)) {
        result.replace(" params ", " parameters ", Qt::CaseInsensitive);
    }
    if(result.contains(" id ", Qt::CaseInsensitive)) {
        result.replace(" id ", " eye dee ", Qt::CaseInsensitive);
    }
    if(result.contains(" ADSB ", Qt::CaseInsensitive)) {
        result.replace(" ADSB ", " Hey Dee Ess Bee ", Qt::CaseInsensitive);
    }
    if(result.contains(" EKF ", Qt::CaseInsensitive)) {
        result.replace(" EKF ", " Eee Kay Eff ", Qt::CaseInsensitive);
    }
    if(result.contains("PREARM", Qt::CaseInsensitive)) {
        result.replace("PREARM", "pre arm", Qt::CaseInsensitive);
    }
    if(result.contains("PITOT", Qt::CaseInsensitive)) {
        result.replace("PITOT", "pee toe", Qt::CaseInsensitive);
    }

    // Convert negative numbers
    QRegularExpression re(QStringLiteral("(-)[0-9]*\\.?[0-9]"));
    QRegularExpressionMatch reMatch = re.match(result);
    while (reMatch.hasMatch()) {
        if (!reMatch.captured(1).isNull()) {
            // There is a negative prefix
            result.replace(reMatch.capturedStart(1), reMatch.capturedEnd(1) - reMatch.capturedStart(1), translateUnits ? tr(" negative ") : QStringLiteral(" negative "));
        }
        reMatch = re.match(result);
    }

    // Convert real number with decimal point
    re.setPattern(QStringLiteral("([0-9]+)(\\.)([0-9]+)"));
    reMatch = re.match(result);
    while (reMatch.hasMatch()) {
        if (!reMatch.captured(2).isNull()) {
            // There is a decimal point
            result.replace(reMatch.capturedStart(2), reMatch.capturedEnd(2) - reMatch.capturedStart(2), translateUnits ? tr(" point ") : QStringLiteral(" point "));
        }
        reMatch = re.match(result);
    }

    // Convert meter postfix after real number
    re.setPattern(QStringLiteral("[0-9]*\\.?[0-9]\\s?(m)([^A-Za-z]|$)"));
    reMatch = re.match(result);
    while (reMatch.hasMatch()) {
        if (!reMatch.captured(1).isNull()) {
            // There is a meter postfix
            result.replace(reMatch.capturedStart(1), reMatch.capturedEnd(1) - reMatch.capturedStart(1), translateUnits ? tr(" meters") : QStringLiteral(" meters"));
        }
        reMatch = re.match(result);
    }

    int number;
    if(getMillisecondString(string, match, number) && number > 1000) {
        if(number < 60000) {
            int seconds = number / 1000;
            newNumber = QString("%1 second%2").arg(seconds).arg(seconds > 1 ? "s" : "");
        } else {
            int minutes = number / 60000;
            int seconds = (number - (minutes * 60000)) / 1000;
            if (!seconds) {
                newNumber = QString("%1 minute%2").arg(minutes).arg(minutes > 1 ? "s" : "");
            } else {
                newNumber = QString("%1 minute%2 and %3 second%4").arg(minutes).arg(minutes > 1 ? "s" : "").arg(seconds).arg(seconds > 1 ? "s" : "");
            }
        }
        result.replace(match, newNumber);
    }
    return result;
}
