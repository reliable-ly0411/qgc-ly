/****************************************************************************
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

#pragma once

#include <QCryptographicHash>
#include <QDataStream>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QPointer>
#include <QSoundEffect>
#include <QStandardPaths>
#include <QStringList>
#include <QTemporaryFile>
#include <QTimer>
#include <QUrl>

#include <functional>
#include <memory>
#include <utility>

/// Plays pre-rendered Microsoft Xiaoxiao clips using the same filename format as TitanPlanner.
class XiaoxiaoAudio : public QObject
{
public:
    explicit XiaoxiaoAudio(std::function<void(bool)> finished, QObject *parent)
        : QObject(parent)
        , _finished(std::move(finished))
    {
        _loadTimer.setSingleShot(true);
        connect(&_loadTimer, &QTimer::timeout, this, [this] {
            if (_state == State::Loading) {
                _complete(false);
            }
        });
    }

    static QUrl clipFor(const QString &text)
    {
        const QString name = QStringLiteral("/Speech/zh-CN-XiaoxiaoNeural/") + _textHash(text) + QStringLiteral(".wav");
        const QString resource = QStringLiteral(":") + name;
        if (QFileInfo::exists(resource)) {
            return QUrl(QStringLiteral("qrc") + resource);
        }
        const QString directory = QStandardPaths::writableLocation(QStandardPaths::AppDataLocation);
        if (directory.isEmpty()) {
            return {};
        }
        const QFileInfo clip(directory + name);
        if (!clip.isFile() || clip.size() <= 44 || clip.size() > 32 * 1024 * 1024) {
            return {};
        }
        return QUrl::fromLocalFile(clip.filePath());
    }

    static QStringList integerParts(int value)
    {
        if (value < 0 || value > 99999999) {
            return {};
        }

        const uint highGroup = value / 10000;
        const uint lowGroup = value % 10000;
        QString number;
        if (highGroup != 0) {
            number = _integerGroup(highGroup, true) + QStringLiteral("万");
            if (lowGroup != 0 && lowGroup < 1000) {
                number += QChar(u'零');
            }
        }
        number += _integerGroup(lowGroup, highGroup == 0);
        if (value == 0) {
            number = QStringLiteral("零");
        }

        QStringList parts;
        for (QChar ch : number) {
            parts.append(QString(ch));
        }
        return parts;
    }

    static QStringList gpsDistanceParts(const QString &integer, int tenths, bool preArm)
    {
        if (integer.isEmpty() || integer.size() > 8 || tenths < 0 || tenths > 9) {
            return {};
        }
        int distance = 0;
        for (QChar ch : integer) {
            if (ch < QLatin1Char('0') || ch > QLatin1Char('9')) {
                return {};
            }
            distance = distance * 10 + (ch.unicode() - '0');
        }

        const QString digits = QStringLiteral("零一二三四五六七八九");
        QStringList parts{preArm ? QStringLiteral("解锁前检查，GPS 位置相差") : QStringLiteral("解锁检查，GPS 位置相差")};
        parts << integerParts(distance) << QStringLiteral("点") << QString(digits.at(tenths)) << QStringLiteral("米");
        return parts;
    }

    static std::unique_ptr<QTemporaryFile> compose(const QStringList &parts)
    {
        if (parts.isEmpty()) {
            return {};
        }
        QByteArray pcm;
        for (const QString &part : parts) {
            QFile resource(QStringLiteral(":/Speech/zh-CN-XiaoxiaoNeural/parts/") + _textHash(part) + QStringLiteral(".pcm"));
            if (!resource.open(QIODevice::ReadOnly)) {
                return {};
            }
            const QByteArray samples = resource.readAll();
            if (resource.error() != QFileDevice::NoError || samples.isEmpty() || samples.size() % 2 != 0) {
                return {};
            }
            pcm.append(samples);
        }

        auto file = std::make_unique<QTemporaryFile>(QDir::temp().filePath(QStringLiteral("qgc-xiaoxiao-XXXXXX.wav")));
        if (!file->open()) {
            return {};
        }
        // The bundled fragments contain only little-endian 24 kHz, 16-bit mono samples.
        const auto size = static_cast<quint32>(pcm.size());
        QDataStream wav(file.get());
        wav.setByteOrder(QDataStream::LittleEndian);
        wav.writeRawData("RIFF", 4);
        wav << quint32(36 + size);
        wav.writeRawData("WAVEfmt ", 8);
        wav << quint32(16) << quint16(1) << quint16(1) << quint32(24000) << quint32(48000) << quint16(2) << quint16(16);
        wav.writeRawData("data", 4);
        wav << size;
        if (wav.writeRawData(pcm.constData(), static_cast<int>(size)) != static_cast<int>(size)
            || wav.status() != QDataStream::Ok || !file->flush()) {
            return {};
        }
        file->close();
        return file;
    }

    void play(const QUrl &source, std::unique_ptr<QTemporaryFile> composedClip)
    {
        if (isActive()) {
            stop();
        }
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
        // Qt 5 PulseAudio can leave a new source corked if its asynchronous flush
        // finishes after play(). Use a fresh effect when switching sources.
        if (_effect && _effect->source() != source) {
            _effect.reset();
        }
#endif
        if (!_effect) {
            _effect = std::make_unique<QSoundEffect>();
            const QPointer<QSoundEffect> effect(_effect.get());
            connect(_effect.get(), &QSoundEffect::statusChanged, this, [this, effect] {
                if (effect) {
                    _startWhenReady();
                }
            }, Qt::QueuedConnection);
            connect(_effect.get(), &QSoundEffect::playingChanged, this, [this, effect] {
                if (effect && _state == State::Playing && !effect->isPlaying()) {
                    _complete(true);
                }
            }, Qt::QueuedConnection);
        }
        _composedClip = std::move(composedClip);
        _state = State::Loading;
        _loadTimer.start(3000);
        _effect->setSource(source);
        // A repeated file can already be loaded, so a status change is not guaranteed.
        const QPointer<QSoundEffect> effect(_effect.get());
        QMetaObject::invokeMethod(this, [this, effect] {
            if (effect) {
                _startWhenReady();
            }
        }, Qt::QueuedConnection);
    }

    bool isActive() const { return _state != State::Idle; }

    bool cancelIfLoading()
    {
        if (_state != State::Loading) {
            return false;
        }
        stop();
        return true;
    }

    void stop()
    {
        _loadTimer.stop();
        _state = State::Idle;
        if (_effect) {
            _effect->stop();
        }
        // Invalidate queued callbacks before a retry, even for the same URL.
        _effect.reset();
        _composedClip.reset();
    }

private:
    enum class State { Idle, Loading, Playing };

    static QString _textHash(const QString &text)
    {
        return QString::fromLatin1(QCryptographicHash::hash(text.normalized(QString::NormalizationForm_C).toUtf8(),
                                                            QCryptographicHash::Sha256).toHex());
    }

    static QString _integerGroup(uint group, bool omitLeadingOne)
    {
        const QString digits = QStringLiteral("零一二三四五六七八九");
        const QString units = QStringLiteral("千百十");
        constexpr uint divisors[] = {1000, 100, 10, 1};
        QString number;
        bool pendingZero = false;
        for (int i = 0; i < 4; ++i) {
            const uint digit = group / divisors[i] % 10;
            if (digit == 0) {
                pendingZero = !number.isEmpty();
                continue;
            }
            if (pendingZero) {
                number += digits.at(0);
                pendingZero = false;
            }
            if (!(omitLeadingOne && number.isEmpty() && divisors[i] == 10 && digit == 1)) {
                number += digits.at(static_cast<int>(digit));
            }
            if (divisors[i] != 1) {
                number += units.at(i);
            }
        }
        return number;
    }

    void _discardComposedClip()
    {
        if (_composedClip) {
            _effect->setSource(QUrl());
            _composedClip.reset();
        }
    }

    void _startWhenReady()
    {
        if (_state != State::Loading) {
            return;
        }
        if (_effect->status() == QSoundEffect::Ready) {
            _loadTimer.stop();
            _state = State::Playing;
            _effect->play();
            if (!_effect->isPlaying()) {
                _complete(false);
            }
        } else if (_effect->status() == QSoundEffect::Null || _effect->status() == QSoundEffect::Error) {
            _complete(false);
        }
    }

    void _complete(bool played)
    {
        _loadTimer.stop();
        _state = State::Idle;
        if (played) {
            _discardComposedClip();
        } else {
            // A timed-out backend may still be loading the old source.
            _effect.reset();
            _composedClip.reset();
        }
        _finished(played);
    }

    // Destroy the effect before removing a file it may still be reading.
    std::unique_ptr<QTemporaryFile> _composedClip;
    std::unique_ptr<QSoundEffect> _effect;
    QTimer _loadTimer;
    std::function<void(bool)> _finished;
    State _state = State::Idle;
};
