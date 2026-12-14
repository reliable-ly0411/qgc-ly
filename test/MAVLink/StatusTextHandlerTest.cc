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

void StatusTextHandlerTest::_testFirmwareStatusNotes()
{
    // ArduPilot 913e171eca (AP_Arming, AP_Baro, AP_GPS, AP_NavEKF2/3)
    // and PX4 935addf1d6 (commander/HealthAndArmingChecks/checks).
    const struct {
        QString text;
        QString note;
    } cases[] = {
        {"PreArm: Gyros not calibrated", "解锁前检查：陀螺仪未校准"},
        {"Arm: No SD card", "解锁检查：未检测到 SD 卡"},
        {"PreArm: GPS 1: Bad fix", "解锁前检查：GPS 1 定位质量不佳"},
        {"Arm: GPS 2: not healthy", "解锁检查：GPS 2 状态异常"},
        {"PreArm: GPS positions differ by  3.0m", "解锁前检查：GPS 定位相差 3.0 米"},
        {"PreArm: GPS and AHRS differ by 12.0m", "解锁前检查：GPS 与 AHRS 定位相差 12.0 米"},
        {"GPS 2: was not found", "未找到 GPS 2"},
        {"Barometer 1 calibration complete", "气压计 1 校准完成"},
        {"EKF2 IMU1 origin set", "EKF2 IMU1 已设置原点"},
        {"EKF3 IMU0 is using external nav data", "EKF3 IMU0 正在使用外部导航数据"},
        {"Preflight Fail: High Gyro Bias", "飞行前检查失败：陀螺仪零偏过大"},
        {"Preflight Fail: system power unavailable", "飞行前检查失败：系统供电不可用"},
        {"Preflight Fail: Gyro 0 uncalibrated", "飞行前检查失败：陀螺仪 0 未校准"},
        {"Preflight Fail: No valid data from Baro 1", "飞行前检查失败：气压计 1 无有效数据"},
        {"Preflight Fail: Compass Sensor 2 missing", "飞行前检查失败：未检测到罗盘 2"},
        {"No SD card", {}},
        {"PreArm: GPS 0: Bad fix", {}},
        {"Arm: GPS 1: not healthy!", {}},
        {"PreArm: GPS and AHRS differ by 1.25m", {}},
        {"EKF2 IMU1 origin set extra", {}},
        {"Preflight Fail: Compass Sensor %u missing", {}},
        {"Preflight Fail: Compass Sensor 02 missing", {}},
        {"Preflight Fail: Compass Sensor -1 missing", {}},
        {"Preflight Fail: Compass Sensor 2 missing\n", {}},
        {"Preflight Fail: Gyro 0 uncalibrated &lt;extra&gt;", {}},
        {"Preflight Fail: Baro 0 uncalibrated", {}},
        {"prefix Barometer 1 calibration complete", {}},
    };
    StatusTextHandler handler;
    for (const auto &sample : cases) {
        handler.clearMessages();
        handler.setEnhancedSimplifiedChinese(false);
        handler.handleHTMLEscapedTextMessage(MAV_COMP_ID_AUTOPILOT1, MAV_SEVERITY_WARNING, sample.text, {});
        const QString original = handler.formattedMessages();
        handler.setEnhancedSimplifiedChinese(true);
        const auto *message = handler.messages().first();
        QCOMPARE(message->getText(), sample.text);
        QCOMPARE(message->getSeverity(), MAV_SEVERITY_WARNING);
        QString expected = original;
        if (!sample.note.isEmpty()) {
            QVERIFY(original.contains(sample.text));
            expected.replace(sample.text, sample.text + QStringLiteral("<br/>【译】") + sample.note);
        }
        QCOMPARE(handler.formattedMessages(), expected);
        handler.setEnhancedSimplifiedChinese(false);
        QCOMPARE(handler.formattedMessages(), original);
    }
}
