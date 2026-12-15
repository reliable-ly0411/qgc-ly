/****************************************************************************
 *
 * (c) 2009-2024 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

#include "AudioOutput.h"
#include "XiaoxiaoAudio.h"
#include "Fact.h"
#include "QGCLoggingCategory.h"
#include "QGCApplication.h"

#include <QtCore/QRegularExpression>
#include <QtCore/qapplicationstatic.h>
#include <QtTextToSpeech/QTextToSpeech>
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
#include <QtCore/QCoreApplication>
#include <QtCore/QProcess>
#include <QtCore/QStandardPaths>
#include <QtMultimedia/QAudioDevice>
#include <QtMultimedia/QMediaDevices>
#endif

#include <algorithm>
#include <utility>

QGC_LOGGING_CATEGORY(AudioOutputLog, "qgc.audio.audiooutput");
// qt.speech.tts.flite
// qt.speech.tts.android

const QHash<QString, QString> AudioOutput::_textHash = {
    { "ERR",            "error" },
    { "POSCTL",         "Position Control" },
    { "ALTCTL",         "Altitude Control" },
    { "AUTO_RTL",       "auto return to launch" },
    { "RTL",            "return To launch" },
    { "ACCEL",          "accelerometer" },
    { "RC_MAP_MODE_SW", "RC mode switch" },
    { "REJ",            "rejected" },
    { "WP",             "waypoint" },
    { "CMD",            "command" },
    { "COMPID",         "component eye dee" },
    { "PARAMS",         "parameters" },
    { "ID",             "I.D." },
    { "ADSB",           "A.D.S.B." },
    { "EKF",            "E.K.F." },
    { "PREARM",         "pre arm" },
    { "PITOT",          "pee toe" },
    { "SERVOX_FUNCTION","Servo X Function" },
};

Q_APPLICATION_STATIC(AudioOutput, _audioOutput);

AudioOutput::AudioOutput(QObject *parent)
    : QObject(parent)
    , _engine(new QTextToSpeech(QStringLiteral("none"), this))
{
    // Bound both asynchronous startup and playback. A broken backend may never return to Ready.
    _speechTimer.setSingleShot(true);
    (void) connect(_engine, &QTextToSpeech::stateChanged, this, [this](QTextToSpeech::State state) {
        if (!_speechTimer.isActive()) {
            return;
        }
        if (state == QTextToSpeech::Ready || state == QTextToSpeech::Error) {
            _speechTimer.stop();
            // A backend can signal completion synchronously inside say().
            QTimer::singleShot(0, this, &AudioOutput::_resumeSpeech);
        } else if (_speechTimeoutMs > 0) {
            _speechTimer.start(std::exchange(_speechTimeoutMs, 0));
        }
    });
    (void) connect(&_speechTimer, &QTimer::timeout, this, [this] {
        qCWarning(AudioOutputLog) << "Speech timed out, advancing the queue";
        _engine->stop();
        _resumeSpeech();
    });
}

AudioOutput::~AudioOutput()
{
    // qCDebug(AudioOutputLog) << this;
}

AudioOutput *AudioOutput::instance()
{
    return _audioOutput();
}

#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
// spd_open can wait for daemon startup even after a sink appears. Let the
// system client complete that handshake without blocking the GUI event loop.
void AudioOutput::_initSpeechDispatcher()
{
    auto *devices = new QMediaDevices(this);
    const auto start = [this, devices] {
        devices->blockSignals(true);
        devices->deleteLater();
        if (!_engine->setEngine(QString())) {
            qCWarning(AudioOutputLog) << "Failed to set the TTS engine.";
        } else {
            _engine->setVolume(_muted ? 0.0 : 1.0);
        }
    };
    const auto check = [this, devices, start] {
        if (QMediaDevices::audioOutputs().isEmpty() || _probingSpeech) {
            return;
        }
        const auto client = QStandardPaths::findExecutable(QStringLiteral("spd-say"));
        if (client.isEmpty()) {
            start(); // Some distributions ship the Qt plugin without the CLI.
            return;
        }
        _probingSpeech = true;
        auto *probe = new QProcess(devices);
        const auto complete = [this, start, probe](bool ready) {
            probe->deleteLater();
            _probingSpeech = false;
            if (ready && !QMediaDevices::audioOutputs().isEmpty()) {
                start();
            } else {
                qCWarning(AudioOutputLog) << "Speech Dispatcher unavailable";
            }
            const QString pending = std::exchange(_pendingEnglish, QString());
            if (!pending.isEmpty()) {
                _speakEnglish(pending);
            }
        };
        connect(probe, &QProcess::finished, this, [complete, probe](int code, QProcess::ExitStatus status) {
            complete(status == QProcess::NormalExit && code == 0 && !probe->readAllStandardOutput().trimmed().isEmpty());
        });
        connect(probe, &QProcess::errorOccurred, this, [complete](QProcess::ProcessError error) {
            if (error == QProcess::FailedToStart) {
                complete(false);
            }
        });
        connect(qApp, &QCoreApplication::aboutToQuit, probe, [probe] {
            if (probe->state() != QProcess::NotRunning) {
                probe->blockSignals(true);
                probe->kill();
                probe->waitForFinished(250);
            }
        });
        QTimer::singleShot(3000, probe, &QProcess::kill);
        probe->setStandardErrorFile(QProcess::nullDevice());
        probe->start(client, {QStringLiteral("--list-output-modules")});
    };
    connect(devices, &QMediaDevices::audioOutputsChanged, devices, check);
    if (QMediaDevices::audioOutputs().isEmpty()) {
        qCInfo(AudioOutputLog) << "Deferring speech synthesis until audio output is available";
    } else {
        check();
    }
}
#endif

void AudioOutput::init(Fact *mutedFact)
{
    Q_CHECK_PTR(mutedFact);

    if (_initialized) {
        return;
    }

    const auto engines = QTextToSpeech::availableEngines();
    const auto startEngine = [this] {
        if (!_engine->setEngine(QString())) {
            qCWarning(AudioOutputLog) << "Failed to set the TTS engine.";
        }
    };
    if (!engines.isEmpty()) {
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
        if (engines.contains(QStringLiteral("speechd"))) {
            _initSpeechDispatcher();
        } else
#endif
        {
            startEngine();
        }
    }

    (void) connect(_engine, &QTextToSpeech::engineChanged, this, [this](const QString &engine) {
        qCDebug(AudioOutputLog) << "TTS Engine set to:" << engine;
        const QLocale defaultLocale = QLocale("en_US");
        if (_engine->availableLocales().contains(defaultLocale)) {
            _engine->setLocale(defaultLocale);
        }
    });

    (void) connect(mutedFact, &Fact::valueChanged, this, [this](QVariant value) {
        setMuted(value.toBool());
    });

    if (AudioOutputLog().isDebugEnabled()) {
        (void) connect(_engine, &QTextToSpeech::stateChanged, this, [this](QTextToSpeech::State state) {
            qCDebug(AudioOutputLog) << "TTS State changed to:" << state;
        });
        (void) connect(_engine, &QTextToSpeech::errorOccurred, this, [](QTextToSpeech::ErrorReason reason, const QString &errorString) {
            qCDebug(AudioOutputLog) << "TTS Error occurred. Reason:" << reason << ", Message:" << errorString;
        });
        (void) connect(_engine, &QTextToSpeech::localeChanged, this, [](const QLocale &locale) {
            qCDebug(AudioOutputLog) << "TTS Locale change to:" << locale;
        });
        (void) connect(_engine, &QTextToSpeech::volumeChanged, this, [](double volume) {
            qCDebug(AudioOutputLog) << "TTS Volume changed to:" << volume;
        });
        (void) connect(_engine, &QTextToSpeech::sayingWord, this, [](const QString &word, qsizetype id, qsizetype start, qsizetype length) {
            qCDebug(AudioOutputLog) << "TTS Saying:" << word << "ID:" << id << "Start:" << start << "Length:" << length;
        });
    }

    connect(qgcApp(), &QGCApplication::languageChanged, this, &AudioOutput::_languageChanged);
    setMuted(mutedFact->rawValue().toBool());
    _initialized = true;

    qCDebug(AudioOutputLog) << "AudioOutput initialized with muted state:" << _muted;
}

void AudioOutput::setMuted(bool muted)
{
    if (_muted.exchange(muted) == muted) {
        return;
    }
    (void) QMetaObject::invokeMethod(this, [this, muted] {
        if (_muted != muted) {
            return;
        }
        _engine->setVolume(muted ? 0.0 : 1.0);
        if (muted) {
            _texts.clear();
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
            _pendingEnglish.clear();
#endif
            if (_xiaoxiao) {
                _xiaoxiao->stop();
                _speechFallback.clear();
            }
            if (_speechTimer.isActive() || _engine->state() == QTextToSpeech::Speaking) {
                _speechTimer.stop();
                _engine->stop();
            }
        }
        qCDebug(AudioOutputLog) << "AudioOutput muted state set to:" << muted;
    }, Qt::AutoConnection);
}

void AudioOutput::say(const QString &text, TextMods textMods)
{
    _queueSpeech(text, QString(), textMods);
}

void AudioOutput::sayLocalized(const QString &text, const QString &englishText, const QStringList &clipParts)
{
    _queueSpeech(text, englishText, TextMod::None, clipParts);
}

QStringList AudioOutput::integerSpeechParts(int value)
{
    return XiaoxiaoAudio::integerParts(value);
}

void AudioOutput::sayArduPilotStatusText(const QString & text)
{
    if (qgcApp()->isEnhancedSimplifiedChinese()) {
        if (text == QStringLiteral("GCS Failsafe")) {
            sayLocalized(QStringLiteral("地面站通信丢失保护已触发"), text.toLower());
            return;
        }
        if (text == QStringLiteral("GCS Failsafe Cleared")) {
            sayLocalized(QStringLiteral("地面站通信丢失保护已解除"), text.toLower());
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
                    sayLocalized(detail.arg(check), text.toLower());
                } else {
                    const QString digits = QStringLiteral("零一二三四五六七八九");
                    const QString distance = match.captured(3) + QStringLiteral("点") + digits.at(match.captured(4).toInt());
                    _queueSpeech(detail.arg(check, distance), text.toLower(), TextMod::None,
                                 XiaoxiaoAudio::gpsDistanceParts(match.captured(3), match.captured(4).toInt(),
                                                                 match.captured(1) == QStringLiteral("PreArm")));
                }
                return;
            }
        }
    }
    say(text.toLower());
}

void AudioOutput::_queueSpeech(const QString &text, const QString &englishText, TextMods textMods, QStringList clipParts)
{
    if (!_initialized) {
        if (!qgcApp()->runningUnitTests()) {
            qCWarning(AudioOutputLog) << "AudioOutput not initialized. Call init() before using say().";
        }
        return;
    }

    if (_muted) {
        return;
    }

    const bool enhanced = qgcApp()->isEnhancedSimplifiedChinese();
    const bool hasChineseText = enhanced && !englishText.isNull() && std::any_of(text.cbegin(), text.cend(), [](QChar ch) {
        return ch.script() == QChar::Script_Han;
    });
    const QString &fallback = enhanced && !englishText.isNull() ? englishText : text;
    Utterance utterance {
        hasChineseText ? text : _fixTextMessageForAudio(fallback),
        hasChineseText ? _fixTextMessageForAudio(englishText) : QString(),
        hasChineseText ? std::move(clipParts) : QStringList{}
    };
    if (textMods.testFlag(TextMod::Translate)) {
        utterance.text = tr("%1").arg(utterance.text);
    }
    if (utterance.text.trimmed().isEmpty()) {
        return;
    }

    if (_texts.size() >= kMaxTextQueueSize) {
        _texts.clear();
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
        _pendingEnglish.clear();
#endif
        _speechTimer.stop();
        if (_xiaoxiao) {
            _xiaoxiao->stop();
            _speechFallback.clear();
        }
        _engine->stop();
        qCWarning(AudioOutputLog) << "Text queue exceeded maximum size. Stopped current speech.";
    }
    if (!_speechBusy() && _texts.isEmpty()) {
        _speak(utterance);
    } else {
        _texts.append(utterance);
    }
}

void AudioOutput::_speak(const Utterance &utterance)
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
    if (_muted) {
        return;
    }
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
    // Preserve the first native alert until the probe completes. Recorded
    // clips continue to use their normal path without waiting on speechd.
    if (_probingSpeech) {
        _pendingEnglish = text;
        return;
    }
#endif
    // Qt may advertise Speak even when no engine initialized to handle say().
    if ((_engine->state() == QTextToSpeech::Error && _engine->errorReason() == QTextToSpeech::ErrorReason::Initialization)
        || !_engine->engineCapabilities().testFlag(QTextToSpeech::Capability::Speak)) {
        QTimer::singleShot(0, this, &AudioOutput::_resumeSpeech);
        return;
    }
    const bool enhanced = qgcApp()->isEnhancedSimplifiedChinese();
    if (!enhanced) {
        _restoreOriginalVoice();
    }
    const bool needsEnglishVoice = enhanced
        || (_engine->voice().name().isEmpty() && qgcApp()->getCurrentLanguage().language() == QLocale::English);
    if (needsEnglishVoice && _engine->locale().language() != QLocale::English) {
        const auto locales = _engine->availableLocales();
        const QLocale preferred(QStringLiteral("en_US"));
        const auto english = std::find_if(locales.cbegin(), locales.cend(), [](const QLocale &locale) {
            return locale.language() == QLocale::English;
        });
        if (english != locales.cend()) {
            const NativeVoice nativeVoice {_engine->locale(), _engine->voice()};
            _engine->setLocale(locales.contains(preferred) ? preferred : *english);
            if (enhanced && !_originalNativeVoice && !nativeVoice.voice.name().isEmpty()
                && _engine->locale().language() == QLocale::English) {
                _originalNativeVoice = nativeVoice;
            }
        }
    }
    // Allow long messages to finish even at a slow speech rate.
    _speechTimeoutMs = 15000 + 500 * static_cast<int>(qMin<qsizetype>(text.size(), 3600));
    _speechTimer.start(3000);
    _engine->say(text);
}

bool AudioOutput::_speechBusy() const
{
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
    if (!_pendingEnglish.isEmpty()) {
        return true;
    }
#endif
    // Stale backend state after stop() must not block subsequent clips.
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
        _engine->setLocale(original->locale);
        _engine->setVoice(original->voice);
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
    if (!_muted && !_texts.isEmpty()) {
        _speak(_texts.takeFirst());
    }
}

QString AudioOutput::_fixTextMessageForAudio(const QString &string)
{
    QString result = string;
    result = _replaceAbbreviations(result);
    result = _replaceNegativeSigns(result);
    result = _replaceDecimalPoints(result);
    result = _replaceMeters(result);
    result = _convertMilliseconds(result);
    return result;
}

QString AudioOutput::_replaceAbbreviations(const QString &input)
{
    QString output = input;

    const QStringList wordList = input.split(' ', Qt::SkipEmptyParts);
    for (const QString &word : wordList) {
        const QString upperWord = word.toUpper();
        if (_textHash.contains(upperWord)) {
            (void) output.replace(word, _textHash.value(upperWord));
        }
    }

    return output;
}

QString AudioOutput::_replaceNegativeSigns(const QString &input)
{
    static const QRegularExpression negNumRegex(QStringLiteral("-\\s*(?=\\d)"));
    Q_ASSERT(negNumRegex.isValid());

    QString output = input;
    (void) output.replace(negNumRegex, "negative ");
    return output;
}

QString AudioOutput::_replaceDecimalPoints(const QString &input)
{
    static const QRegularExpression realNumRegex(QStringLiteral("([0-9]+)(\\.)([0-9]+)"));
    Q_ASSERT(realNumRegex.isValid());

    QString output = input;
    QRegularExpressionMatch realNumRegexMatch = realNumRegex.match(output);
    while (realNumRegexMatch.hasMatch()) {
        if (!realNumRegexMatch.captured(2).isNull()) {
            (void) output.replace(realNumRegexMatch.capturedStart(2), realNumRegexMatch.capturedEnd(2) - realNumRegexMatch.capturedStart(2), QStringLiteral(" point "));
        }
        realNumRegexMatch = realNumRegex.match(output);
    }

    return output;
}

QString AudioOutput::_replaceMeters(const QString &input)
{
    static const QRegularExpression realNumMeterRegex(QStringLiteral("[0-9]*\\.?[0-9]\\s?(m)([^A-Za-z]|$)"));
    Q_ASSERT(realNumMeterRegex.isValid());

    QString output = input;
    QRegularExpressionMatch realNumMeterRegexMatch = realNumMeterRegex.match(output);
    while (realNumMeterRegexMatch.hasMatch()) {
        if (!realNumMeterRegexMatch.captured(1).isNull()) {
            (void) output.replace(realNumMeterRegexMatch.capturedStart(1), realNumMeterRegexMatch.capturedEnd(1) - realNumMeterRegexMatch.capturedStart(1), QStringLiteral(" meters"));
        }
        realNumMeterRegexMatch = realNumMeterRegex.match(output);
    }

    return output;
}

QString AudioOutput::_convertMilliseconds(const QString &input)
{
    QString result = input;

    QString match;
    int number;
    if (_getMillisecondString(input, match, number) && (number >= 1000)) {
        QString newNumber;
        if (number < 60000) {
            const int seconds = number / 1000;
            const int ms = number - (seconds * 1000);
            newNumber = QStringLiteral("%1 second%2").arg(seconds).arg(seconds > 1 ? "s" : "");
            if (ms > 0) {
                (void) newNumber.append(QStringLiteral(" and %1 millisecond").arg(ms));
            }
        } else {
            const int minutes = number / 60000;
            const int seconds = (number - (minutes * 60000)) / 1000;
            newNumber = QStringLiteral("%1 minute%2").arg(minutes).arg(minutes > 1 ? "s" : "");
            if (seconds > 0) {
                (void) newNumber.append(QStringLiteral(" and %1 second%2").arg(seconds).arg(seconds > 1 ? "s" : ""));
            }
        }
        (void) result.replace(match, newNumber);
    }

    return result;
}

bool AudioOutput::_getMillisecondString(const QString &string, QString &match, int &number)
{
    static const QRegularExpression msRegex("((?<number>[0-9]+)ms)");
    Q_ASSERT(msRegex.isValid());

    bool result = false;

    QRegularExpressionMatch regexpMatch = msRegex.match(string);
    if (regexpMatch.hasMatch()) {
        match = regexpMatch.captured(0);
        const QString numberStr = regexpMatch.captured("number");
        number = numberStr.toInt();
        result = true;
    }

    return result;
}
