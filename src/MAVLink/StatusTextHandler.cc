/****************************************************************************
 *
 * (c) 2009-2024 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

#include "StatusTextHandler.h"
#include <QGCLoggingCategory.h>

#include <QtCore/QHash>
#include <QtCore/QRegularExpression>
#include <QtCore/QTimer>
#include <QtCore/QDateTime>

QGC_LOGGING_CATEGORY(StatusTextHandlerLog, "qgc.mavlink.statustexthandler")

StatusText::StatusText(MAV_COMPONENT componentid, MAV_SEVERITY severity, const QString &text, const QString &description, const QString &prefix)
    : m_compId(componentid)
    , m_severity(severity)
    , m_text(text)
    , m_description(description)
    , m_prefix(prefix)
{
    // qCDebug(StatusTextHandlerLog) << Q_FUNC_INFO << this;
}

bool StatusText::severityIsError() const
{
    switch (m_severity) {
        case MAV_SEVERITY_EMERGENCY:
        case MAV_SEVERITY_ALERT:
        case MAV_SEVERITY_CRITICAL:
        case MAV_SEVERITY_ERROR:
            return true;

        default:
            return false;
    }
}

StatusTextHandler::StatusTextHandler(QObject *parent)
    : QObject(parent)
    , m_chunkedStatusTextTimer(new QTimer(this))
{
    // qCDebug(StatusTextHandlerLog) << Q_FUNC_INFO << this;

    m_chunkedStatusTextTimer->setSingleShot(true);
    m_chunkedStatusTextTimer->setInterval(1000);
    (void) connect(m_chunkedStatusTextTimer, &QTimer::timeout, this, &StatusTextHandler::_chunkedStatusTextTimeout);
}

StatusTextHandler::~StatusTextHandler()
{
    clearMessages();

    // qCDebug(StatusTextHandlerLog) << Q_FUNC_INFO << this;
}

QString StatusTextHandler::getMessageText(const mavlink_message_t &message)
{
    QByteArray b;

    b.resize(MAVLINK_MSG_STATUSTEXT_FIELD_TEXT_LEN + 1);
    (void) mavlink_msg_statustext_get_text(&message, b.data());

    // Ensure NUL-termination
    b[b.length()-1] = '\0';

    const QString text = QString::fromLocal8Bit(b.constData(), std::strlen(b.constData()));

    return text;
}

QString StatusTextHandler::formattedMessages() const
{
    QString result;
    for (const StatusText *message: messages()) {
        (void) result.prepend(message->getFormattedText());
    }

    return result;
}

void StatusTextHandler::clearMessages()
{
    qDeleteAll(m_messages);
    m_messages.clear();

    m_errorCount = 0;
    m_warningCount = 0;
    m_normalCount = 0;

    _handleTextMessage(0);
}

void StatusTextHandler::resetAllMessages()
{
    const uint32_t count = messageCount();
    const MessageType type = m_messageType;

    m_errorCount = 0;
    m_warningCount = 0;
    m_normalCount = 0;
    m_messageCount = 0;
    m_messageType = MessageType::MessageNone;

    if (count != messageCount()) {
        emit messageCountChanged(0);
    }

    if (type != m_messageType) {
        emit messageTypeChanged();
    }
}

void StatusTextHandler::resetErrorLevelMessages()
{
    const uint32_t prevMessageCount = messageCount();
    const MessageType prevMessagetype = m_messageType;

    m_messageCount -= getErrorCount();
    m_errorCount = 0;

    if (getWarningCount() > 0) {
        m_messageType = MessageType::MessageWarning;
    } else if (getNormalCount() > 0) {
        m_messageType = MessageType::MessageNormal;
    } else {
        m_messageType = MessageType::MessageNone;
    }

    if (prevMessageCount != messageCount()) {
        emit messageCountChanged(messageCount());
    }

    if (prevMessagetype != m_messageType) {
        emit messageTypeChanged();
    }
}

// Match whole messages only. Never interpret arbitrary firmware text as markup.
static QString chineseStatusNote(const QString &text)
{
    static const QHash<QString, QString> notes = {
        {"GCS Failsafe", "地面站通信丢失保护已触发"},
        {"GCS Failsafe Cleared", "地面站通信丢失保护已解除"},
        {"Radio Failsafe", "遥控失联保护已触发"},
        {"Radio Failsafe Cleared", "遥控失联保护已解除"},
        {"Takeoff detected", "检测到起飞"},
        {"Landing detected", "检测到着陆"},
        // ArduPilot 913e171eca: AP_Baro, AP_Compass, AP_Logger and GCS_Common.
        {"Calibrating barometer", "正在校准气压计"},
        {"Updating barometer calibration", "正在更新气压计校准数据"},
        {"Barometer calibration complete", "气压计校准完成"},
        {"Baro: no sensors found, skipping calibration", "气压计：未找到传感器，跳过校准"},
        {"Compass cal requires GPS lock", "罗盘校准需要 GPS 定位"},
        {"Mag: no position available", "磁力计：无可用位置信息"},
        {"Chip full, logging stopped", "存储芯片已满，日志记录已停止"},
        // PX4 935addf1d6: commander/HealthAndArmingChecks/checks.
        {"Preflight Fail: ekf2 missing data", "飞行前检查失败：EKF2 缺少数据"},
        {"Preflight Fail: heading estimate invalid", "飞行前检查失败：航向估计无效"},
        {"Preflight Fail: horizontal velocity unstable", "飞行前检查失败：水平速度不稳定"},
        {"Preflight Fail: vertical velocity unstable", "飞行前检查失败：垂直速度不稳定"},
        {"Preflight Fail: horizontal position unstable", "飞行前检查失败：水平位置不稳定"},
        {"Preflight Fail: height estimate not stable", "飞行前检查失败：高度估计不稳定"},
        {"Preflight Fail: High Accelerometer Bias", "飞行前检查失败：加速度计零偏过大"},
        {"Preflight Fail: High Gyro Bias", "飞行前检查失败：陀螺仪零偏过大"},
        {"Preflight Fail: no heading reference", "飞行前检查失败：无航向参考"},
        {"Preflight Fail: Global position estimate required", "飞行前检查失败：需要全球位置估计"},
        {"Preflight Fail: Home position required", "飞行前检查失败：需要返航点位置"},
        {"Preflight Fail: system power unavailable", "飞行前检查失败：系统供电不可用"},
        {"Preflight Fail: Missing FMU SD Card", "飞行前检查失败：未检测到 FMU 的 SD 卡"},
        {"Preflight Fail: Crash dumps present on SD", "飞行前检查失败：SD 卡上有崩溃转储文件"},
        {"Preflight Fail: Task watchdog dumps present on SD", "飞行前检查失败：SD 卡上有任务看门狗转储文件"},
        {"Preflight Fail: Battery unhealthy", "飞行前检查失败：电池状态异常"},
        {"Preflight Fail: Airspeed invalid", "飞行前检查失败：空速无效"},
        {"Preflight Fail: Airspeed too high", "飞行前检查失败：空速过高"},
        {"Preflight Fail: Power module not connected", "飞行前检查失败：电源模块未连接"},
        {"Preflight Fail: ESC telemetry missing", "飞行前检查失败：缺少电调遥测数据"},
    };
    const auto it = notes.constFind(text);
    if (it != notes.cend()) {
        return it.value();
    }

    if (text.startsWith("PreArm: ") || text.startsWith("Arm: ")) {
        static const QHash<QString, QString> checks = {
            {"RC not calibrated", "遥控器未校准"},
            {"Safety Switch", "安全开关处于保护状态"},
            {"Hardware safety switch", "硬件安全开关处于保护状态"},
            // ArduPilot 913e171eca: AP_Arming::check_failed details.
            {"AHRS: waiting for home", "AHRS：正在等待返航点位置"},
            {"Gyros not healthy", "陀螺仪状态异常"},
            {"Gyros not calibrated", "陀螺仪未校准"},
            {"Accels not healthy", "加速度计状态异常"},
            {"3D Accel calibration needed", "需要进行加速度计三维校准"},
            {"Accels calibrated requires reboot", "加速度计已校准，需要重启"},
            {"temperature cal running", "正在进行温度校准"},
            {"Compass calibration running", "正在校准罗盘"},
            {"Compass calibrated requires reboot", "罗盘已校准，需要重启"},
            {"Compass offsets too high", "罗盘偏移量过大"},
            {"Compasses inconsistent", "罗盘读数不一致"},
            {"No SD card", "未检测到 SD 卡"},
            {"Downloading logs", "正在下载日志"},
            {"Logging not started", "日志记录尚未开始"},
            {"Need 3D Fix", "需要三维定位"},
            {"High GPS HDOP", "GPS 水平精度因子过高"},
            {"Compass not calibrated", "罗盘未校准"},
            {"Compass not healthy", "罗盘状态异常"},
            {"Accels inconsistent", "加速度计读数不一致"},
            {"Gyros inconsistent", "陀螺仪读数不一致"},
            {"Logging failed", "日志记录失败"},
        };
        const QString prefix = text.startsWith("PreArm: ") ? QStringLiteral("解锁前检查：") : QStringLiteral("解锁检查：");
        const QString detail = text.section(": ", 1);
        const auto check = checks.constFind(detail);
        if (check != checks.cend()) {
            return prefix + check.value();
        }
        static const QRegularExpression gpsFix(QStringLiteral(R"(^GPS ([1-9][0-9]*): (Bad fix|not healthy)\z)"));
        const auto fix = gpsFix.match(detail);
        if (fix.hasMatch()) {
            return prefix + QStringLiteral("GPS %1 ").arg(fix.captured(1))
                + (fix.captured(2) == "Bad fix" ? QStringLiteral("定位质量不佳") : QStringLiteral("状态异常"));
        }
        static const QRegularExpression gpsDistance(QStringLiteral(R"(^GPS (positions|and AHRS) differ by +([0-9]+\.[0-9])m\z)"));
        const auto match = gpsDistance.match(detail);
        if (match.hasMatch()) {
            return prefix + (match.captured(1) == "positions" ? QStringLiteral("GPS 定位相差 %1 米")
                                                             : QStringLiteral("GPS 与 AHRS 定位相差 %1 米")).arg(match.captured(2));
        }
    }

    // Match the entire firmware format, substituting only a decimal instance number.
    if (text.startsWith("Preflight Fail: ")) {
        static const QHash<QString, QString> sensors = {
            {"Accel Sensor %u missing", "未检测到加速度计 %1"},
            {"Gyro Sensor %u missing", "未检测到陀螺仪 %1"},
            {"Compass Sensor %u missing", "未检测到罗盘 %1"},
            {"Distance Sensor %u missing", "未检测到距离传感器 %1"},
            {"barometer %u missing", "未检测到气压计 %1"},
            {"No valid data from Accel %u", "加速度计 %1 无有效数据"},
            {"No valid data from Gyro %u", "陀螺仪 %1 无有效数据"},
            {"No valid data from Compass %u", "罗盘 %1 无有效数据"},
            {"No valid data from Baro %u", "气压计 %1 无有效数据"},
            {"No valid distance sensor %u data", "距离传感器 %1 无有效数据"},
            {"Accel %u uncalibrated", "加速度计 %1 未校准"},
            {"Gyro %u uncalibrated", "陀螺仪 %1 未校准"},
            {"Compass %u uncalibrated", "罗盘 %1 未校准"},
            {"Compass %u fault", "罗盘 %1 故障"},
        };
        QString detail = text.mid(QStringLiteral("Preflight Fail: ").size());
        static const QRegularExpression number(QStringLiteral(R"(\b(0|[1-9][0-9]*)\b)"));
        const auto instance = number.match(detail);
        if (instance.hasMatch()) {
            detail.replace(instance.capturedStart(), instance.capturedLength(), QStringLiteral("%u"));
            const auto sensor = sensors.constFind(detail);
            if (sensor != sensors.cend()) {
                return QStringLiteral("飞行前检查失败：") + sensor.value().arg(instance.captured());
            }
        }
    }

    static const QRegularExpression barometer(QStringLiteral(R"(^Barometer ([1-9][0-9]*) calibration complete\z)"));
    const auto baro = barometer.match(text);
    if (baro.hasMatch()) {
        return QStringLiteral("气压计 %1 校准完成").arg(baro.captured(1));
    }
    static const QRegularExpression gpsMissing(QStringLiteral(R"(^GPS ([1-9][0-9]*): was not found\z)"));
    const auto gps = gpsMissing.match(text);
    if (gps.hasMatch()) {
        return QStringLiteral("未找到 GPS %1").arg(gps.captured(1));
    }

    static const QRegularExpression ekf(QStringLiteral(R"(^(EKF[23] IMU[0-9]+) ([A-Za-z ]+)\z)"));
    const auto match = ekf.match(text);
    if (match.hasMatch()) {
        static const QHash<QString, QString> ekfNotes = {
            {"is using GPS", "正在使用 GPS"},
            {"tilt alignment complete", "已完成倾斜对准"},
            {"origin set", "已设置原点"},
            {"is using external nav data", "正在使用外部导航数据"},
            {"is using range beacons", "正在使用测距信标"},
        };
        const auto note = ekfNotes.constFind(match.captured(2));
        if (note != ekfNotes.cend()) {
            return match.captured(1) + QStringLiteral(" ") + note.value();
        }
    }
    return {};
}

void StatusTextHandler::setEnhancedSimplifiedChinese(bool enabled)
{
    m_enhancedSimplifiedChinese = enabled;
    // The severity text can change even when switching between two non-enhanced locales.
    for (StatusText *message : m_messages) {
        message->setFormatedText(_formatMessage(*message));
    }
}

QString StatusTextHandler::_formatMessage(const StatusText &message) const
{
    const QString text = message.getText();
    const QString description = message.description();
    // With pre-wrap a leftover CR before <br/> creates a second line break.
    const auto withLineBreaks = [](QString html) {
        html.replace("\r\n", "\n");
        html.replace("\n", "<br/>");
        return html;
    };
    QString htmlText = withLineBreaks(text);

    if (m_enhancedSimplifiedChinese) {
        const QString note = chineseStatusNote(text);
        if (!note.isEmpty()) {
            htmlText += QStringLiteral("<br/>【译】") + note.toHtmlEscaped();
        }
    }

    // TODO: handle text + description separately in the UI
    if (!description.isEmpty()) {
        (void) htmlText.append(QStringLiteral("<br/><small><small>"));
        (void) htmlText.append(withLineBreaks(description));
        (void) htmlText.append(QStringLiteral("</small></small>"));
    }

    QString severityText;
    switch (message.getSeverity()) {
        case MAV_SEVERITY_EMERGENCY:
            severityText = tr("EMERGENCY");
            break;

        case MAV_SEVERITY_ALERT:
            severityText = tr("ALERT");
            break;

        case MAV_SEVERITY_CRITICAL:
            severityText = tr("Critical");
            break;

        case MAV_SEVERITY_ERROR:
            severityText = tr("Error");
            break;

        case MAV_SEVERITY_WARNING:
            severityText = tr("Warning");
            break;

        case MAV_SEVERITY_NOTICE:
            severityText = tr("Notice");
            break;

        case MAV_SEVERITY_INFO:
            severityText = tr("Info");
            break;

        case MAV_SEVERITY_DEBUG:
            severityText = tr("Debug");
            break;

        default:
            qCWarning(StatusTextHandlerLog) << Q_FUNC_INFO << "Invalid MAV_SEVERITY";
            break;
    }

    return message.prefix() + severityText + QStringLiteral(": ") + htmlText + QStringLiteral("</font><br/>");
}

void StatusTextHandler::handleHTMLEscapedTextMessage(MAV_COMPONENT compId, MAV_SEVERITY severity, const QString &text, const QString &description)
{
    if (m_activeComponent == MAV_COMPONENT::MAV_COMPONENT_ENUM_END) {
        m_activeComponent = compId;
    }

    if (compId != m_activeComponent) {
        m_multiComp = true;
    }

    MessageType messageType = MessageType::MessageNone;

    // Color the output depending on the message severity. We have 3 distinct cases:
    // 1: If we have an ERROR or worse, make it bigger, bolder, and highlight it red.
    // 2: If we have a warning or notice, just make it bold and color it orange.
    // 3: Otherwise color it the standard color, white.
    QString style;
    switch (severity) {
        case MAV_SEVERITY_EMERGENCY:
        case MAV_SEVERITY_ALERT:
        case MAV_SEVERITY_CRITICAL:
        case MAV_SEVERITY_ERROR:
            style = QStringLiteral("<#E>");
            messageType = MessageType::MessageError;
            break;

        case MAV_SEVERITY_NOTICE:
        case MAV_SEVERITY_WARNING:
            style = QStringLiteral("<#I>");
            messageType = MessageType::MessageWarning;
            break;

        default:
            style = QStringLiteral("<#N>");
            messageType = MessageType::MessageNormal;
            break;
    }

    QString compString;
    if (m_multiComp) {
        compString = QString("COMP:%1").arg(compId);
    }

    const QString dateString = QDateTime::currentDateTime().toString("hh:mm:ss.zzz");

    const QString prefix = QString("<font style=\"%1\">[%2 %3] ").arg(style, dateString, compString);
    StatusText* const message = new StatusText(compId, severity, text, description, prefix);
    message->setFormatedText(_formatMessage(*message));
    emit newFormattedMessage(message->getFormattedText());

    (void) m_messages.append(message);
    const uint32_t count = m_messages.count();

    _handleTextMessage(count, messageType);

    if (message->severityIsError()) {
        emit newErrorMessage(message->getText());
    }
}

void StatusTextHandler::mavlinkMessageReceived(const mavlink_message_t &message)
{
    if (message.msgid != MAVLINK_MSG_ID_STATUSTEXT) {
        return;
    }

    _handleStatusText(message);
}

void StatusTextHandler::_handleStatusText(const mavlink_message_t &message)
{
    mavlink_statustext_t statustext;
    mavlink_msg_statustext_decode(&message, &statustext);

    const QString messageText = getMessageText(message);
    const bool includesNullTerminator = messageText.length() < MAVLINK_MSG_STATUSTEXT_FIELD_TEXT_LEN;

    const MAV_COMPONENT compId = static_cast<MAV_COMPONENT>(message.compid);
    if (m_chunkedStatusTextInfoMap.contains(compId) && (m_chunkedStatusTextInfoMap.value(compId).chunkId != statustext.id)) {
        // We have an incomplete chunked status still pending
        (void) m_chunkedStatusTextInfoMap.value(compId).rgMessageChunks.append(QString());
        _chunkedStatusTextCompleted(compId);
    }

    if (statustext.id == 0) {
        // Non-chunked status text. We still use common chunked text output mechanism.
        ChunkedStatusTextInfo_t chunkedInfo;
        chunkedInfo.chunkId = 0;
        chunkedInfo.severity = static_cast<MAV_SEVERITY>(statustext.severity);
        (void) chunkedInfo.rgMessageChunks.append(messageText);
        (void) m_chunkedStatusTextInfoMap.insert(compId, chunkedInfo);
    } else {
        if (m_chunkedStatusTextInfoMap.contains(compId)) {
            // A chunk sequence is in progress
            QStringList& chunks = m_chunkedStatusTextInfoMap[compId].rgMessageChunks;
            if (statustext.chunk_seq > chunks.size()) {
                // We are missing some chunks in between, fill them in as missing
                for (size_t i = chunks.size(); i < statustext.chunk_seq; i++) {
                    (void) chunks.append(QString());
                }
            }

            (void) chunks.append(messageText);
        } else {
            // Starting a new chunk sequence
            ChunkedStatusTextInfo_t chunkedInfo;
            chunkedInfo.chunkId = statustext.id;
            chunkedInfo.severity = static_cast<MAV_SEVERITY>(statustext.severity);
            (void) chunkedInfo.rgMessageChunks.append(messageText);
            (void) m_chunkedStatusTextInfoMap.insert(compId, chunkedInfo);
        }

        m_chunkedStatusTextTimer->start();
    }

    if ((statustext.id == 0) || includesNullTerminator) {
        m_chunkedStatusTextTimer->stop();
        _chunkedStatusTextCompleted(compId);
    }
}

void StatusTextHandler::_chunkedStatusTextTimeout()
{
    for (auto compId : m_chunkedStatusTextInfoMap.keys()) {
        auto& chunkedInfo = m_chunkedStatusTextInfoMap[compId];
        (void) chunkedInfo.rgMessageChunks.append(QString());
        _chunkedStatusTextCompleted(compId);
    }
}

void StatusTextHandler::_chunkedStatusTextCompleted(MAV_COMPONENT compId)
{
    const ChunkedStatusTextInfo_t& chunkedInfo = m_chunkedStatusTextInfoMap.value(compId);
    const MAV_SEVERITY severity = chunkedInfo.severity;

    QString messageText;
    for (const QString& chunk : std::as_const(chunkedInfo.rgMessageChunks)) {
        if (chunk.isEmpty()) {
            (void) messageText.append(tr(" ... ", "Indicates missing chunk from chunked STATUS_TEXT"));
        } else {
            (void) messageText.append(chunk);
        }
    }

    (void) m_chunkedStatusTextInfoMap.remove(compId);

    emit textMessageReceived(compId, severity, messageText, "");
}

void StatusTextHandler::_handleTextMessage(uint32_t newCount, MessageType messageType)
{
    if (newCount == 0) {
        resetAllMessages();
        return;
    }

    switch (messageType) {
        case MessageType::MessageNormal:
            m_normalCount++;
            break;

        case MessageType::MessageWarning:
            m_warningCount++;
            break;

        case MessageType::MessageError:
            m_errorCount++;
            m_errorCountTotal++;
            break;

        case MessageType::MessageNone:
        default:
            qCWarning(StatusTextHandlerLog) << Q_FUNC_INFO << "Invalid MessageType";
            break;
    }

    const uint32_t count = getErrorCount() + getWarningCount() + getNormalCount();
    if (count != messageCount()) {
        m_messageCount = count;
        emit messageCountChanged(messageCount());
    }

    // messageType represents the worst message which hasn't been viewed yet
    MessageType newMessageType = MessageType::MessageNone;
    if (getErrorCount() > 0) {
        newMessageType = MessageType::MessageError;
    } else if (getWarningCount() > 0) {
        newMessageType = MessageType::MessageWarning;
    } else if (getNormalCount() > 0) {
        newMessageType = MessageType::MessageNormal;
    }

    if (newMessageType != m_messageType) {
        m_messageType = newMessageType;
        emit messageTypeChanged();
    }
}
