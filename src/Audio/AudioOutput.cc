/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

#include <QApplication>
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
#include <QAudioDeviceInfo>
#include <QProcess>
#include <QStandardPaths>
#endif
#include <QDebug>
#include <QRegularExpression>

#include <algorithm>
#include <utility>

#include "AudioOutput.h"
#include "XiaoxiaoAudio.h"
#include "QGCApplication.h"
#include "QGC.h"
#include "SettingsManager.h"
#include "Fact.h"

AudioOutput::AudioOutput(QGCApplication* app, QGCToolbox* toolbox)
    : QGCTool   (app, toolbox)
    , _tts      (nullptr)
{
    if (qgcApp()->runningUnitTests()) {
        // Cloud based unit tests don't have speech capabilty. If you try to crank up
        // speech engine it will pop a qWarning which prevents usage of QT_FATAL_WARNINGS
        return;
    }

    _initSpeech();
}

void AudioOutput::_initSpeech()
{
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
    if (QTextToSpeech::availableEngines().contains(QStringLiteral("speechd"))) {
        // Virtual ALSA devices can exist even without a default output.
        if (_probingSpeech || QAudioDeviceInfo::defaultOutputDevice().isNull()) {
            return;
        }
        // spd_open can block the GUI even with a valid sink. Probe asynchronously
        // where the system client is installed. Recorded clips need no handshake.
        const auto client = QStandardPaths::findExecutable(QStringLiteral("spd-say"));
        if (!client.isEmpty()) {
            _probingSpeech = true;
            auto* probe = new QProcess(this);
            const auto complete = [this, probe](bool ready) {
                probe->deleteLater();
                _probingSpeech = false;
                if (ready && !QAudioDeviceInfo::defaultOutputDevice().isNull()) {
                    _createSpeechEngine();
                }
                const auto pending = std::exchange(_pendingEnglish, QString());
                if (!pending.isEmpty()) {
                    _speakEnglish(pending);
                }
            };
            connect(probe, &QProcess::errorOccurred, this, [complete](QProcess::ProcessError error) {
                if (error == QProcess::FailedToStart) {
                    complete(false);
                }
            });
            connect(probe, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), this,
                    [complete, probe](int code, QProcess::ExitStatus status) {
                complete(status == QProcess::NormalExit && code == 0 && !probe->readAllStandardOutput().trimmed().isEmpty());
            });
            connect(QCoreApplication::instance(), &QCoreApplication::aboutToQuit, probe, &QProcess::kill);
            QTimer::singleShot(3000, probe, &QProcess::kill);
            probe->setStandardErrorFile(QProcess::nullDevice());
            probe->start(client, {QStringLiteral("--list-output-modules")});
            return;
        }
    }
#endif
    _createSpeechEngine();
}

void AudioOutput::_createSpeechEngine()
{
    _tts = new QTextToSpeech(this);

    //-- Force TTS engine to English as all incoming messages from the autopilot
    //   are in English and not localized.
#ifdef Q_OS_LINUX
    _tts->setLocale(QLocale("en_US"));
#endif
    // Bound both asynchronous startup and playback, even if stop() leaves a stale state.
    _speechTimer.setSingleShot(true);
    connect(_tts, &QTextToSpeech::stateChanged, this, [this](QTextToSpeech::State state) {
        if (!_speechTimer.isActive()) {
            return;
        }
        if (state == QTextToSpeech::Ready || state == QTextToSpeech::BackendError) {
            _speechTimer.stop();
            // Some backends emit Ready synchronously inside say().
            QTimer::singleShot(0, this, &AudioOutput::_resumeSpeech);
        } else if (_speechTimeoutMs > 0) {
            _speechTimer.start(std::exchange(_speechTimeoutMs, 0));
        }
    });
    connect(&_speechTimer, &QTimer::timeout, this, [this] {
        _tts->stop();
        _resumeSpeech();
    });
}

void AudioOutput::setToolbox(QGCToolbox* toolbox)
{
    QGCTool::setToolbox(toolbox);
    if (qgcApp()->runningUnitTests()) {
        return;
    }
    connect(qgcApp(), &QGCApplication::languageChanged, this, &AudioOutput::_languageChanged);
    const auto* mutedFact = toolbox->settingsManager()->appSettings()->audioMuted();
    connect(mutedFact, &Fact::rawValueChanged, this, [this](const QVariant& value) {
        if (!value.toBool()) {
            return;
        }
        _texts.clear();
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
        _pendingEnglish.clear();
#endif
        if (_xiaoxiao) {
            _xiaoxiao->stop();
            _speechFallback.clear();
        }
        if (_speechTimer.isActive()) {
            _speechTimer.stop();
            _tts->stop();
        }
    });
}

void AudioOutput::say(const QString& text)
{
    _queueSpeech(text, QString());
}

void AudioOutput::sayLocalized(const QString& text, const QString& englishText, const QStringList &clipParts)
{
    _queueSpeech(text, englishText, clipParts);
}

QStringList AudioOutput::integerSpeechParts(int value)
{
    return XiaoxiaoAudio::integerParts(value);
}

void AudioOutput::sayArduPilotStatusText(const QString& text)
{
    if (qgcApp()->isEnhancedSimplifiedChinese()) {
        if (text == QStringLiteral("GCS Failsafe")) {
            sayLocalized(QStringLiteral("地面站通信丢失保护已触发"), text);
            return;
        }
        if (text == QStringLiteral("GCS Failsafe Cleared")) {
            sayLocalized(QStringLiteral("地面站通信丢失保护已解除"), text);
            return;
        }

        static const QRegularExpression pattern(QStringLiteral(
            "^(PreArm|Arm): (?:(Safety Switch|Hardware safety switch)|GPS positions differ by +([0-9]+)\\.([0-9])m)\\z"));
        const auto match = pattern.match(text);
        if (match.hasMatch()) {
            const char* checkKey = match.captured(1) == QStringLiteral("PreArm")
                ? QT_TR_NOOP("Pre-arm check") : QT_TR_NOOP("Arming check");
            const QString check = tr(checkKey);
            const bool safetySwitch = !match.captured(2).isEmpty();
            const char* detailKey = safetySwitch ? QT_TR_NOOP("%1: Safety switch engaged")
                : QT_TR_NOOP("%1: GPS positions differ by %2 meters");
            const QString detail = tr(detailKey);
            if (check != QString::fromLatin1(checkKey) && detail != QString::fromLatin1(detailKey)) {
                if (safetySwitch) {
                    sayLocalized(detail.arg(check), text);
                } else {
                    const QString digits = QStringLiteral("零一二三四五六七八九");
                    const QString distance = match.captured(3) + QStringLiteral("点") + digits.at(match.captured(4).toInt());
                    _queueSpeech(detail.arg(check, distance), text,
                                 XiaoxiaoAudio::gpsDistanceParts(match.captured(3), match.captured(4).toInt(),
                                                                 match.captured(1) == QStringLiteral("PreArm")));
                }
                return;
            }
        }
    }
    say(text);
}

void AudioOutput::_queueSpeech(const QString& text, const QString& englishText, QStringList clipParts)
{
    if (!_toolbox || qgcApp()->runningUnitTests()) {
        qDebug() << "say" << text;
        return;
    }
    if (_isMuted()) {
        return;
    }

    // Retry on a fresh, unmuted alert if output was missing at startup.
    if (!_tts) {
        _initSpeech();
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
        if (!_tts && !_probingSpeech) {
            return;
        }
#endif
    }

    const bool enhanced = qgcApp()->isEnhancedSimplifiedChinese();
    const bool hasChineseText = enhanced && !englishText.isNull() && std::any_of(text.cbegin(), text.cend(), [](QChar ch) {
        return ch.script() == QChar::Script_Han;
    });
    const QString& fallback = enhanced && !englishText.isNull() ? englishText : text;
    const Utterance utterance {
        hasChineseText ? text : _fixTextMessageForAudio(fallback, !enhanced),
        hasChineseText ? _fixTextMessageForAudio(englishText, false) : QString(),
        hasChineseText ? std::move(clipParts) : QStringList{}
    };
    if (utterance.text.trimmed().isEmpty()) {
        return;
    }
    if (_speechBusy() || !_texts.isEmpty()) {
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
    if (qgcApp()->isEnhancedSimplifiedChinese() && !utterance.englishText.isNull()) {
        QUrl clip = XiaoxiaoAudio::clipFor(utterance.text.trimmed());
        std::unique_ptr<QTemporaryFile> composedClip;
        if (clip.isEmpty() && !utterance.clipParts.isEmpty()) {
            composedClip = XiaoxiaoAudio::compose(utterance.clipParts);
            if (composedClip) {
                clip = QUrl::fromLocalFile(composedClip->fileName());
            }
        }
        if (!clip.isEmpty()) {
            if (!_xiaoxiao) {
                _xiaoxiao = new XiaoxiaoAudio([this](bool played) {
                    const QString fallback = std::exchange(_speechFallback, QString());
                    if (played) {
                        _resumeSpeech();
                    } else {
                        _speakEnglish(fallback);
                    }
                }, this);
            }
            _speechFallback = utterance.englishText;
            _xiaoxiao->play(clip, std::move(composedClip));
            return;
        }
    }
    _speakEnglish(utterance.englishText.isNull() ? utterance.text : utterance.englishText);
}

void AudioOutput::_speakEnglish(const QString &text)
{
    if (_isMuted()) {
        return;
    }
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
    if (_probingSpeech) {
        _pendingEnglish = text;
        return;
    }
#endif
    if (!_tts || _tts->state() == QTextToSpeech::BackendError) {
        QTimer::singleShot(0, this, &AudioOutput::_resumeSpeech);
        return;
    }
    const bool enhanced = qgcApp()->isEnhancedSimplifiedChinese();
    if (!enhanced) {
        _restoreOriginalVoice();
    }
    if (enhanced && _tts->locale().language() != QLocale::English) {
        const auto locales = _tts->availableLocales();
        const QLocale preferred(QStringLiteral("en_US"));
        const auto english = std::find_if(locales.cbegin(), locales.cend(), [](const QLocale &locale) {
            return locale.language() == QLocale::English;
        });
        if (english != locales.cend()) {
            const NativeVoice nativeVoice {_tts->locale(), _tts->voice()};
            _tts->setLocale(locales.contains(preferred) ? preferred : *english);
            if (enhanced && !_originalNativeVoice && !nativeVoice.voice.name().isEmpty()
                && _tts->locale().language() == QLocale::English) {
                _originalNativeVoice = nativeVoice;
            }
        }
    }
    // Allow long messages to finish even at a slow speech rate.
    _speechTimeoutMs = 15000 + 500 * qMin(text.size(), 3600);
    _speechTimer.start(3000);
    _tts->say(text);
}

bool AudioOutput::_isMuted() const
{
    return _toolbox->settingsManager()->appSettings()->audioMuted()->rawValue().toBool();
}

bool AudioOutput::_speechBusy() const
{
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
    if (!_pendingEnglish.isEmpty()) {
        return true;
    }
#endif
    return _speechTimer.isActive() || (_xiaoxiao && _xiaoxiao->isActive());
}

void AudioOutput::_languageChanged()
{
    if (qgcApp()->isEnhancedSimplifiedChinese()) {
        return;
    }

    // Keep each pending alert in order, with only the original text available for speech.
    for (Utterance &utterance : _texts) {
        if (!utterance.englishText.isNull()) {
            utterance.text = std::exchange(utterance.englishText, QString());
            utterance.clipParts.clear();
        }
    }
    // A clip already speaking may finish. A clip still loading uses its native fallback.
    if (_xiaoxiao && _xiaoxiao->cancelIfLoading()) {
        _speakEnglish(std::exchange(_speechFallback, QString()));
    } else {
        _resumeSpeech();
    }
}

void AudioOutput::_restoreOriginalVoice()
{
    if (const auto original = std::exchange(_originalNativeVoice, std::nullopt)) {
        _tts->setLocale(original->locale);
        _tts->setVoice(original->voice);
    }
}

void AudioOutput::_resumeSpeech()
{
    if (_speechBusy()) {
        return;
    }
    if (!qgcApp()->isEnhancedSimplifiedChinese()) {
        _restoreOriginalVoice();
    }
    if (!_isMuted() && !_texts.isEmpty()) {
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
