// Compiled only by check_clip_loading.py with a silent QSoundEffect double.
#include "XiaoxiaoAudio.h"
#include <QCoreApplication>
#include <QDebug>
#include <QEventLoop>
#include <QTimer>
#include <cassert>

static void drain()
{
    QCoreApplication::sendPostedEvents(nullptr, QEvent::MetaCall);
    QCoreApplication::sendPostedEvents(nullptr, QEvent::MetaCall);
}

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    using Effect = QSoundEffect;
    const QUrl first("test:first"), second("test:second");
    QList<bool> results;
    XiaoxiaoAudio player([&](bool ok) { results.append(ok); }, nullptr);

    player.play(first, {});
    Effect::last->update(Effect::Null);
    drain();
    const bool nullFailed = !player.isActive() && results == QList<bool>{false};
    qInfo() << "Null completed once:" << nullFailed;

    player.play(second, {});
    QPointer<Effect> loading(Effect::last);
    assert(loading->status() == Effect::Loading);
    QEventLoop loop;
    QTimer::singleShot(3500, &loop, &QEventLoop::quit);
    loop.exec();
    const bool timedOut = !player.isActive() && results.size() == 2 && !results.last();
    qInfo() << "Loading timed out:" << timedOut;
    if (!nullFailed || !timedOut) return 1;
    assert(!loading);

    player.play(first, {});
    Effect::last->update(Effect::Error);
    Effect::last->update(Effect::Error);
    drain();
    assert(results.size() == 3 && !results.last() && !player.isActive());
    player.play(first, {});
    Effect::last->canPlay = false;
    Effect::last->update(Effect::Ready);
    drain();
    assert(results.size() == 4 && !results.last() && !player.isActive());

    player.play(first, {});
    Effect::last->update(Effect::Ready);
    assert(player.cancelIfLoading());
    // The cancelled request's queued checks run before this marker. They
    // must not start the new request, even if it is already ready.
    QMetaObject::invokeMethod(&app, [&] {
        assert(player.isActive() && Effect::starts == 1 && results.size() == 4);
    }, Qt::QueuedConnection);
    player.play(first, {});
    Effect::last->update(Effect::Ready);
    Effect::last->update(Effect::Ready);
    drain();
    assert(!player.cancelIfLoading() && Effect::starts == 2);
    Effect::last->stop();
    Effect::last->stop();
    drain();
    assert(results.size() == 5 && results.last() && !player.isActive());

    // Replaying a loaded source must work without another statusChanged.
    player.play(first, {});
    drain();
    assert(Effect::starts == 3 && player.isActive());
    Effect::last->stop();
    player.stop();
    player.play(second, {});
    drain();
    assert(player.isActive() && results.size() == 5);
    Effect::last->update(Effect::Error);
    player.play(first, {});
    drain();
    assert(player.isActive() && results.size() == 5);
    player.stop();
    drain();
    assert(!player.isActive() && results.size() == 5);
    qInfo() << "Silent Qt" << qVersion() << "clip loading checks passed";
}
