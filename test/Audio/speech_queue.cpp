#include <QtCore>
#include <functional>
#include <memory>

static QStringList events;
struct QAudioDeviceInfo {
    inline static bool available = true;
    static QAudioDeviceInfo defaultOutputDevice() { return {}; }
    bool isNull() const { return !available; }
};
struct QVoice { QString name() const { return {}; } };
struct QTextToSpeech : QObject {
    Q_OBJECT
public:
    using QObject::QObject;
    inline static QString engine = "speechd";
    static QStringList availableEngines() { return {engine}; }
    enum State { Ready, Speaking, Paused, BackendError };
    State current = Ready;
    State state() const { return current; }
    void update(State s) { current = s; emit stateChanged(s); }
    QLocale locale() const { return QLocale("en_US"); }
    QVector<QLocale> availableLocales() const { return {}; }
    QVoice voice() const { return {}; }
    void setVoice(QVoice) {}
    void setLocale(QLocale) {}
    bool inside = false;
    bool reentered = false;
    int stops = 0;
    bool readyOnStop = false;
    void stop() {
        ++stops;
        if (readyOnStop) update(Ready);
    }
    void say(const QString &s) {
        if (inside) reentered = true;
        inside = true;
        events << s;
        if (s != "silent") update(Speaking);
        if (s == "sync") update(Ready);
        inside = false;
    }
signals:
    void stateChanged(State);
};

struct XiaoxiaoAudio : QObject {
    XiaoxiaoAudio(std::function<void(bool)> done, QObject *parent) : QObject(parent), finish(done) {}
    std::function<void(bool)> finish;
    static QUrl clipFor(const QString &) { return QUrl("qrc:/silent"); }
    static std::unique_ptr<QTemporaryFile> compose(QStringList) { return {}; }
    static QStringList integerParts(int) { return {}; }
    static QStringList gpsDistanceParts(QString, int, bool) { return {}; }
    void play(QUrl, std::unique_ptr<QTemporaryFile>) { events << "clip"; finish(true); }
    void stop() {}
    bool isActive() const { return false; }
    bool cancelIfLoading() { return false; }
};

struct Fact : QObject {
    Q_OBJECT
public:
    bool muted = false;
    QVariant rawValue() const { return muted; }
    void mute() { muted = true; emit rawValueChanged(true); }
signals:
    void rawValueChanged(QVariant);
};
struct QGCApplication : QObject {
    Q_OBJECT
public:
    bool testing = false;
    bool runningUnitTests() const { return testing; }
    bool isEnhancedSimplifiedChinese() const { return true; }
signals:
    void languageChanged();
};
QGCApplication *qgcApp() { static QGCApplication app; return &app; }
struct QGCToolbox {
    Fact fact;
    QGCToolbox *settingsManager() { return this; }
    QGCToolbox *appSettings() { return this; }
    Fact *audioMuted() { return &fact; }
};
struct QGCTool : QObject {
    QGCTool(QGCApplication *, QGCToolbox *box) : _toolbox(box) {}
    virtual void setToolbox(QGCToolbox *) {}
    QGCToolbox *_toolbox;
};

#include "speech_queue.cpp.moc"
#include "AudioOutput.cc"
#include "AudioOutput.h.moc"

static void wait(int ms = 40)
{
    QEventLoop loop;
    QTimer::singleShot(ms, &loop, &QEventLoop::quit);
    loop.exec();
}

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    int failures = 0;
    auto check = [&](bool ok, const char *name) {
        qInfo() << name << (ok ? "PASS" : "FAIL");
        if (!ok) ++failures;
    };
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
    // Never invoke the host speech client, including in the no-CLI fallback tests.
    QTemporaryDir bin;
    if (!bin.isValid()) return 1;
    qputenv("PATH", bin.path().toLocal8Bit());
    {
        QGCToolbox box;
        qgcApp()->testing = true;
        AudioOutput out(qgcApp(), &box);
        out.setToolbox(&box);
        out.say("unit test");
        check(!out._tts && events.isEmpty(), "unit tests never initialize speech");
        qgcApp()->testing = false;
    }
    QAudioDeviceInfo::available = false;
    {
        QGCToolbox box;
        QTextToSpeech::engine = "other";
        AudioOutput out(qgcApp(), &box);
        check(out._tts, "other engines unaffected");
        QTextToSpeech::engine = "speechd";
    }
    {
        QGCToolbox box;
        AudioOutput out(qgcApp(), &box);
        out.setToolbox(&box);
        out.say("offline");
        check(!out._tts && events.isEmpty() && out._texts.isEmpty(), "no output skips speechd");
        box.fact.mute();
        QAudioDeviceInfo::available = true;
        out.say("muted");
        check(!out._tts && events.isEmpty(), "mute prevents retry");
        box.fact.muted = false;
        out.say("fresh");
        check(out._tts && events == QStringList{"fresh"}, "speech resumes without stale alerts");
        box.fact.mute();
        check(out._tts && out._tts->stops == 1, "mute after recovery");
    }
#endif
    for (auto state : {QTextToSpeech::Ready, QTextToSpeech::BackendError}) {
        QGCToolbox box;
        AudioOutput out(qgcApp(), &box);
        events.clear();
        out._tts->readyOnStop = true;
        out.say("silent");
        out.sayLocalized("测试", "test");
        check(out._speechTimer.interval() == 3000, "startup deadline");
        out._speechTimer.setInterval(5);
        if (state == QTextToSpeech::BackendError) out._tts->update(state);
        wait();
        check(events == QStringList({"silent", "clip"}) && out._tts->stops == (state == QTextToSpeech::Ready),
              state == QTextToSpeech::Ready ? "startup timeout with synchronous stop" : "backend error");
    }
    for (auto state : {QTextToSpeech::Speaking, QTextToSpeech::Paused}) {
        QGCToolbox box;
        AudioOutput out(qgcApp(), &box);
        out.setToolbox(&box);
        events.clear();
        out.say("first");
        const int budget = out._speechTimer.interval();
        out._speechTimer.setInterval(50);
        out._tts->update(state);
        check(budget >= 15000 && out._speechTimer.interval() == 50, "fixed playback deadline");
        out.sayLocalized("测试", "test");
        out._speechTimer.setInterval(5);
        wait();
        check(events == QStringList({"first", "clip"}) && out._tts->stops == 1,
              state == QTextToSpeech::Speaking ? "speaking timeout" : "paused timeout");
    }
    {
        QGCToolbox box;
        AudioOutput out(qgcApp(), &box);
        events.clear();
        out.say("first");
        out.say("sync");
        out.say("last");
        out._tts->update(QTextToSpeech::Ready);
        out.sayLocalized("测试", "test");
        wait();
        check(!out._tts->reentered && events == QStringList({"first", "sync", "last"}), "sync Ready FIFO");
        out._tts->update(QTextToSpeech::Ready);
        wait();
        check(events == QStringList({"first", "sync", "last", "clip"}), "arrival before deferred resume");
    }
    {
        QGCToolbox box;
        AudioOutput out(qgcApp(), &box);
        out.setToolbox(&box);
        events.clear();
        const QString sentence(600, 'a');
        out.say(sentence);
        out.sayLocalized("测试", "test");
        check(out._speechTimer.interval() >= 300000 && events.size() == 1, "long sentence");
        out._tts->update(QTextToSpeech::Paused);
        out._speechTimer.setInterval(5);
        box.fact.mute();
        wait();
        check(events.size() == 1 && out._texts.isEmpty() && out._tts->stops == 1
              && !out._speechTimer.isActive(), "mute clears paused speech");
        box.fact.muted = false;
        out.sayLocalized("测试", "test");
        check(events.size() == 2 && events.last() == "clip", "fresh clip after mute");
    }
#if defined(Q_OS_LINUX) && !defined(Q_OS_ANDROID)
    QFile client(bin.filePath("spd-say"));
    if (!client.open(QIODevice::WriteOnly)) return 1;
    client.write("#!/bin/sh\n[ \"$1\" = --list-output-modules ] || exit 2\n"
                 "if [ -n \"$STALL\" ]; then exec /bin/sleep 10; fi\necho module\n");
    client.close();
    if (!client.setPermissions(QFile::ReadOwner | QFile::ExeOwner)) return 1;
    for (const bool stall : {false, true}) {
        qputenv("STALL", stall ? "1" : "");
        QGCToolbox box;
        AudioOutput out(qgcApp(), &box);
        out.setToolbox(&box);
        events.clear();
        out.sayLocalized("测试", "test");
        out.say("first");
        out.sayLocalized("测试", "test");
        check(out._probingSpeech && !out._tts && events == QStringList{"clip"},
              "clip available during one asynchronous probe");
        QElapsedTimer timer;
        timer.start();
        while (out._probingSpeech && timer.elapsed() < 4500) wait(20);
        wait();
        if (stall) {
            check(!out._probingSpeech && !out._tts && events == QStringList({"clip", "clip"}),
                  "probe timeout releases queued clip");
        } else {
            check(out._tts && events == QStringList({"clip", "first"}), "speech after probe");
            if (out._tts) out._tts->update(QTextToSpeech::Ready);
            wait();
            check(events == QStringList({"clip", "first", "clip"}), "probe preserves order");
        }
    }
    {
        qputenv("STALL", "");
        QGCToolbox box;
        AudioOutput out(qgcApp(), &box);
        out.setToolbox(&box);
        events.clear();
        out.say("pending");
        box.fact.mute();
        box.fact.muted = false;
        QElapsedTimer timer;
        timer.start();
        while (out._probingSpeech && timer.elapsed() < 1000) wait(20);
        check(out._tts && events.isEmpty(), "mute discards pending native speech");
    }
#endif
    return failures;
}
