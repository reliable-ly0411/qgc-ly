/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

#include "AudioOutputTest.h"
#include "AudioOutput.h"
#include "XiaoxiaoAudio.h"

#include <QTextToSpeech>

#include <QtTest/QTest>

void AudioOutputTest::_testSpokenReplacements()
{
    QString result = AudioOutput::_fixTextMessageForAudio(QStringLiteral("-10.5m, -10.5m. -10.5 m"));
    QCOMPARE(result, QStringLiteral("negative 10 point 5 meters, negative 10 point 5 meters. negative 10 point 5  meters"));
    result = AudioOutput::_fixTextMessageForAudio(QStringLiteral("-10m -10 m"));
    QCOMPARE(result, QStringLiteral("negative 10 meters negative 10  meters"));
    result = AudioOutput::_fixTextMessageForAudio(QStringLiteral("foo -10m -10 m bar"));
    QCOMPARE(result, QStringLiteral("foo negative 10 meters negative 10  meters bar"));
    result = AudioOutput::_fixTextMessageForAudio(QStringLiteral("-foom"));
    QCOMPARE(result, QStringLiteral("-foom"));
    result = AudioOutput::_fixTextMessageForAudio(QStringLiteral("10 moo"));
    QCOMPARE(result, QStringLiteral("10 moo"));
    result = AudioOutput::_fixTextMessageForAudio(QStringLiteral("10moo"));
    QCOMPARE(result, QStringLiteral("10moo"));
    result = AudioOutput::_fixTextMessageForAudio(QStringLiteral("10ms"));
    QCOMPARE(result, QStringLiteral("10ms"));
    result = AudioOutput::_fixTextMessageForAudio(QStringLiteral("1000ms"));
    QCOMPARE(result, QStringLiteral("1 second"));
    result = AudioOutput::_fixTextMessageForAudio(QStringLiteral("1001ms"));
    QCOMPARE(result, QStringLiteral("1 second and 1 millisecond"));
}

void AudioOutputTest::_testClipFailureAndCancellation()
{
    QList<bool> results;
    XiaoxiaoAudio clip([&results](bool played) { results.append(played); }, nullptr);
    clip.play(QUrl(), {});
    QTRY_COMPARE(results.size(), 1);
    QVERIFY(!results.first());
    QVERIFY(!clip.isActive());

    clip.play(QUrl(), {});
    QVERIFY(clip.cancelIfLoading());
    QCoreApplication::processEvents();
    QCOMPARE(results.size(), 1);
    QVERIFY(!clip.isActive());
}

void AudioOutputTest::_testSpeechTimeout()
{
    // Use the uninitialized "none" engine. Simulate a start with no subsequent Ready.
    AudioOutput output;
    output._speechTimeoutMs = 50;
    output._speechTimer.start(3000);
    output._engine->stateChanged(QTextToSpeech::Speaking);
    QCOMPARE(output._speechTimer.interval(), 50);
    QVERIFY(output._speechBusy());
    output._texts.append(AudioOutput::Utterance{QStringLiteral("test"), {}, {}});
    QTRY_VERIFY(!output._speechBusy());
    QVERIFY(output._texts.isEmpty());
}

void AudioOutputTest::_testUnavailableSpeechEngine()
{
    // Qt 6.8 can report Speak even when the "none" engine failed to initialize.
    AudioOutput output;
    output._texts.append(AudioOutput::Utterance{QStringLiteral("first"), {}, {}});
    output._texts.append(AudioOutput::Utterance{QStringLiteral("second"), {}, {}});
    output._resumeSpeech();
    QVERIFY(!output._speechBusy());
    QTRY_VERIFY(output._texts.isEmpty());
    QVERIFY(!output._speechBusy());
}

void AudioOutputTest::_testDeferredSpeech()
{
    for (const auto state : {QTextToSpeech::Ready, QTextToSpeech::Error}) {
        AudioOutput output;
        // Keep the "none" engine. Simulate completion on the backend's say() stack.
        output._initialized = true;
        output._speechTimer.start(3000);
        output.say(QStringLiteral("pending"));
        output._engine->stateChanged(state);
        QVERIFY(!output._speechTimer.isActive());
        QCOMPARE(output._texts.size(), 1);

        // A new arrival before the queued resume must not bypass the pending item.
        output.say(QStringLiteral("later"));
        QCOMPARE(output._texts.size(), 2);
        QCOMPARE(output._texts.first().text, QStringLiteral("pending"));
        QCOMPARE(output._texts.last().text, QStringLiteral("later"));
        QTRY_VERIFY(output._texts.isEmpty());
    }
}
