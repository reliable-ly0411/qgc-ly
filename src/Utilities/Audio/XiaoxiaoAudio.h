/****************************************************************************
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

#pragma once

#include <QCryptographicHash>
#include <QFileInfo>
#include <QSoundEffect>
#include <QStandardPaths>
#include <QUrl>

#include <functional>
#include <utility>

/// Plays pre-rendered Microsoft Xiaoxiao clips using the same filename format as TitanPlanner.
class XiaoxiaoAudio : public QObject
{
public:
    explicit XiaoxiaoAudio(std::function<void(bool)> finished, QObject *parent)
        : QObject(parent)
        , _finished(std::move(finished))
    {
        connect(&_effect, &QSoundEffect::statusChanged, this, [this] { _startWhenReady(); }, Qt::QueuedConnection);
        connect(&_effect, &QSoundEffect::playingChanged, this, [this] {
            if (_state == State::Playing && !_effect.isPlaying()) {
                _complete(true);
            }
        }, Qt::QueuedConnection);
    }

    static QUrl clipFor(const QString &text)
    {
        const QByteArray hash = QCryptographicHash::hash(text.normalized(QString::NormalizationForm_C).toUtf8(),
                                                         QCryptographicHash::Sha256).toHex();
        const QString name = QStringLiteral("/Speech/zh-CN-XiaoxiaoNeural/") + QString::fromLatin1(hash) + QStringLiteral(".wav");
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

    void play(const QUrl &source)
    {
        _state = State::Loading;
        _effect.setSource(source);
        // A repeated file can already be loaded, so a status change is not guaranteed.
        QMetaObject::invokeMethod(this, [this] { _startWhenReady(); }, Qt::QueuedConnection);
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
        _state = State::Idle;
        _effect.stop();
    }

private:
    enum class State { Idle, Loading, Playing };

    void _startWhenReady()
    {
        if (_state != State::Loading) {
            return;
        }
        if (_effect.status() == QSoundEffect::Ready) {
            _state = State::Playing;
            _effect.play();
            if (!_effect.isPlaying()) {
                _complete(false);
            }
        } else if (_effect.status() == QSoundEffect::Error) {
            _complete(false);
        }
    }

    void _complete(bool played)
    {
        _state = State::Idle;
        _finished(played);
    }

    QSoundEffect _effect;
    std::function<void(bool)> _finished;
    State _state = State::Idle;
};
