/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

#include "StatusTextHandlerTest.h"
#include "StatusTextHandler.h"
#include "MAVLinkLib.h"

#include <QtTest/QTest>

void StatusTextHandlerTest::_testGetMessageText()
{
    mavlink_message_t message;
    (void) mavlink_msg_statustext_pack(255, MAV_COMP_ID_USER1, &message, MAV_SEVERITY_INFO,"StatusTextHandlerTest", 0, 0);

    const QString messageText = StatusTextHandler::getMessageText(message);
    QCOMPARE(messageText, "StatusTextHandlerTest");
}

void StatusTextHandlerTest::_testHandleTextMessage()
{
    StatusTextHandler* statusTextHandler = new StatusTextHandler(this);

    statusTextHandler->handleHTMLEscapedTextMessage(MAV_COMP_ID_USER1, MAV_SEVERITY_INFO, "StatusTextHandlerTestInfo", "This is the StatusTextHandlerTestInfo Test");
    QString messages = statusTextHandler->formattedMessages();
    QVERIFY(!messages.isEmpty());
    QVERIFY(messages.contains("StatusTextHandlerTestInfo"));
    QCOMPARE(statusTextHandler->getNormalCount(), 1);
    QCOMPARE(statusTextHandler->messageCount(), 1);

    statusTextHandler->handleHTMLEscapedTextMessage(MAV_COMP_ID_USER1, MAV_SEVERITY_WARNING, "StatusTextHandlerTestWarning", "This is the StatusTextHandlerTestWarning Test");
    messages = statusTextHandler->formattedMessages();
    QVERIFY(messages.contains("StatusTextHandlerTestInfo"));
    QVERIFY(messages.contains("StatusTextHandlerTestWarning"));
    QCOMPARE(statusTextHandler->getNormalCount(), 1);
    QCOMPARE(statusTextHandler->getWarningCount(), 1);
    QCOMPARE(statusTextHandler->messageCount(), 2);

    statusTextHandler->clearMessages();
    messages = statusTextHandler->formattedMessages();
    QVERIFY(messages.isEmpty());
    QCOMPARE(statusTextHandler->getNormalCount(), 0);
    QCOMPARE(statusTextHandler->getWarningCount(), 0);
    QCOMPARE(statusTextHandler->messageCount(), 0);
}

void StatusTextHandlerTest::_testChineseStatusNotes()
{
    const QString gps = QStringLiteral("EKF3 IMU0 is using GPS");
    StatusTextHandler standard;
    standard.handleHTMLEscapedTextMessage(MAV_COMP_ID_AUTOPILOT1, MAV_SEVERITY_INFO, gps, {});
    QVERIFY(!standard.formattedMessages().contains("【译】"));

    StatusTextHandler enhanced;
    enhanced.setEnhancedSimplifiedChinese(true);
    QString live;
    connect(&enhanced, &StatusTextHandler::newFormattedMessage, this, [&live](const QString &message) {
        live.prepend(message);
    });
    enhanced.handleHTMLEscapedTextMessage(MAV_COMP_ID_AUTOPILOT1, MAV_SEVERITY_INFO, gps, {});
    QVERIFY(live.contains("EKF3 IMU0 is using GPS<br/>【译】EKF3 IMU0 正在使用 GPS"));
    QCOMPARE(enhanced.messages().first()->getText(), gps);

    const QString prearm = QStringLiteral("PreArm: RC not calibrated");
    QString error;
    connect(&enhanced, &StatusTextHandler::newErrorMessage, this, [&error](const QString &message) {
        error = message;
    });
    enhanced.handleHTMLEscapedTextMessage(MAV_COMP_ID_AUTOPILOT1, MAV_SEVERITY_ERROR, prearm, "description");
    QCOMPARE(error, prearm);
    QVERIFY(live.contains("PreArm: RC not calibrated<br/>【译】解锁前检查：遥控器未校准"));
    QVERIFY(live.indexOf("description") < live.indexOf(gps));
    QCOMPARE(enhanced.getErrorCount(), 1);

    enhanced.handleHTMLEscapedTextMessage(MAV_COMP_ID_AUTOPILOT1, MAV_SEVERITY_WARNING, "Preflight Fail: Battery unhealthy", {});
    QVERIFY(live.contains("飞行前检查失败：电池状态异常"));
    enhanced.handleHTMLEscapedTextMessage(MAV_COMP_ID_AUTOPILOT1, MAV_SEVERITY_INFO, gps + " &lt;unknown&gt;", {});
    QVERIFY(live.contains(gps + " &lt;unknown&gt;</font>"));
    QCOMPARE(live.count("【译】"), 3);
    QCOMPARE(enhanced.messageCount(), 4);
    QCOMPARE(enhanced.formattedMessages(), live);

    const QString beforeSwitch = enhanced.formattedMessages();
    enhanced.setEnhancedSimplifiedChinese(false);
    const QString plain = enhanced.formattedMessages();
    QVERIFY(!plain.contains("【译】"));
    QVERIFY(plain.contains(gps));
    QVERIFY(plain.contains("description"));
    QCOMPARE(enhanced.getErrorCount(), 1);
    QCOMPARE(enhanced.messageCount(), 4);
    enhanced.setEnhancedSimplifiedChinese(true);
    QCOMPARE(enhanced.formattedMessages(), beforeSwitch);
    QCOMPARE(live, beforeSwitch); // No replay of received messages when reformatting.
    enhanced.setEnhancedSimplifiedChinese(false);
    enhanced.handleHTMLEscapedTextMessage(MAV_COMP_ID_AUTOPILOT1, MAV_SEVERITY_INFO, gps, {});
    QCOMPARE(live.count("【译】"), 3);
    QCOMPARE(enhanced.messageCount(), 5);
}
