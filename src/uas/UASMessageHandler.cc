/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/


/*!
 * @file
 *   @brief Message Handler
 *   @author Gus Grubba <gus@auterion.com>
 */

#include "QGCApplication.h"
#include "UASMessageHandler.h"
#include "MultiVehicleManager.h"
#include "Vehicle.h"

#include <QDateTime>
#include <QHash>
#include <QRegularExpression>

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

UASMessage::UASMessage(int componentid, int severity, const QString& text, const QString& description, const QString& prefix)
    : _compId(componentid)
    , _severity(severity)
    , _text(text)
    , _description(description)
    , _prefix(prefix)
{
    _text.replace("\n", "<br/>");
    if (!_description.isEmpty()) {
        _description.replace("\n", "<br/>");
        _description = "<br/><small><small>" + _description + "</small></small>";
    }
}

QString UASMessage::getFormatedText() const
{
    // Format history in the current language, keeping arrival time and component unchanged.
    QString severityText;
    switch (_severity)
    {
    case MAV_SEVERITY_EMERGENCY:
        severityText = UASMessageHandler::tr(" EMERGENCY:");
        break;
    case MAV_SEVERITY_ALERT:
        severityText = UASMessageHandler::tr(" ALERT:");
        break;
    case MAV_SEVERITY_CRITICAL:
        severityText = UASMessageHandler::tr(" Critical:");
        break;
    case MAV_SEVERITY_ERROR:
        severityText = UASMessageHandler::tr(" Error:");
        break;
    case MAV_SEVERITY_WARNING:
        severityText = UASMessageHandler::tr(" Warning:");
        break;
    case MAV_SEVERITY_NOTICE:
        severityText = UASMessageHandler::tr(" Notice:");
        break;
    case MAV_SEVERITY_INFO:
        severityText = UASMessageHandler::tr(" Info:");
        break;
    case MAV_SEVERITY_DEBUG:
        severityText = UASMessageHandler::tr(" Debug:");
        break;
    default:
        break;
    }

    QString html = _prefix + severityText + " " + _text;
    if (qgcApp() && qgcApp()->isEnhancedSimplifiedChinese()) {
        const QString note = chineseStatusNote(_text);
        if (!note.isEmpty()) {
            html += QStringLiteral("<br/>【译】") + note.toHtmlEscaped();
        }
    }
    return html + _description + QStringLiteral("</font><br/>");
}

bool UASMessage::severityIsError() const
{
    switch (_severity) {
        case MAV_SEVERITY_EMERGENCY:
        case MAV_SEVERITY_ALERT:
        case MAV_SEVERITY_CRITICAL:
        case MAV_SEVERITY_ERROR:
            return true;
        default:
            return false;
    }
}

UASMessageHandler::UASMessageHandler(QGCApplication* app, QGCToolbox* toolbox)
    : QGCTool(app, toolbox)
    , _activeVehicle(nullptr)
    , _activeComponent(-1)
    , _multiComp(false)
    , _errorCount(0)
    , _errorCountTotal(0)
    , _warningCount(0)
    , _normalCount(0)
    , _showErrorsInToolbar(false)
    , _multiVehicleManager(nullptr)
{

}

UASMessageHandler::~UASMessageHandler()
{
    clearMessages();
}

void UASMessageHandler::setToolbox(QGCToolbox *toolbox)
{
   QGCTool::setToolbox(toolbox);

   _multiVehicleManager = _toolbox->multiVehicleManager();

   connect(_multiVehicleManager, &MultiVehicleManager::activeVehicleChanged, this, &UASMessageHandler::_activeVehicleChanged);
   emit textMessageReceived(nullptr);
   emit textMessageCountChanged(0);
}

void UASMessageHandler::clearMessages()
{
    _mutex.lock();
    while(_messages.count()) {
        delete _messages.last();
        _messages.pop_back();
    }
    _errorCount   = 0;
    _warningCount = 0;
    _normalCount  = 0;
    _mutex.unlock();
    emit textMessageCountChanged(0);
}

void UASMessageHandler::_activeVehicleChanged(Vehicle* vehicle)
{
    // If we were already attached to an autopilot, disconnect it.
    if (_activeVehicle) {
        disconnect(_activeVehicle, &Vehicle::textMessageReceived, this, &UASMessageHandler::handleTextMessage);
        _activeVehicle = nullptr;
        clearMessages();
        emit textMessageReceived(nullptr);
    }

    // And now if there's an autopilot to follow, set up the UI.
    if (vehicle) {
        // Connect to the new UAS.
        clearMessages();
        _activeVehicle = vehicle;
        connect(_activeVehicle, &Vehicle::textMessageReceived, this, &UASMessageHandler::handleTextMessage);
    }
}

void UASMessageHandler::handleTextMessage(int, int compId, int severity, QString text, QString description)
{
    // Hack to prevent calibration messages from cluttering things up
    if (_activeVehicle->px4Firmware() && text.startsWith(QStringLiteral("[cal] "))) {
        return;
    }

    // Color the output depending on the message severity. We have 3 distinct cases:
    // 1: If we have an ERROR or worse, make it bigger, bolder, and highlight it red.
    // 2: If we have a warning or notice, just make it bold and color it orange.
    // 3: Otherwise color it the standard color, white.

    _mutex.lock();

    if (_activeComponent < 0) {
        _activeComponent = compId;
    }

    if (compId != _activeComponent) {
        _multiComp = true;
    }

    // So first determine the styling based on the severity.
    QString style;
    switch (severity)
    {
    case MAV_SEVERITY_EMERGENCY:
    case MAV_SEVERITY_ALERT:
    case MAV_SEVERITY_CRITICAL:
    case MAV_SEVERITY_ERROR:
        style = QString("<#E>");
        _errorCount++;
        _errorCountTotal++;
        break;
    case MAV_SEVERITY_NOTICE:
    case MAV_SEVERITY_WARNING:
        style = QString("<#I>");
        _warningCount++;
        break;
    default:
        style = QString("<#N>");
        _normalCount++;
        break;
    }

    const QString dateString = QDateTime::currentDateTime().toString("hh:mm:ss.zzz");
    QString compString;
    if (_multiComp) {
        compString = QString(" COMP:%1").arg(compId);
    }
    const QString prefix = QStringLiteral("<font style=\"%1\">[%2%3]").arg(style, dateString, compString);
    UASMessage* message = new UASMessage(compId, severity, text, description, prefix);

    _mutex.unlock();

    emit textMessageReceived(message);

    _messages.append(message);
    int count = _messages.count();
    emit textMessageCountChanged(count);

    if (_showErrorsInToolbar && message->severityIsError()) {
        _app->showCriticalVehicleMessage(message->getText());
    }
}

int UASMessageHandler::getErrorCountTotal() {
    _mutex.lock();
    int c = _errorCountTotal;
    _mutex.unlock();
    return c;
}

int UASMessageHandler::getErrorCount() {
    _mutex.lock();
    int c = _errorCount;
    _errorCount = 0;
    _mutex.unlock();
    return c;
}

int UASMessageHandler::getWarningCount() {
    _mutex.lock();
    int c = _warningCount;
    _warningCount = 0;
    _mutex.unlock();
    return c;
}

int UASMessageHandler::getNormalCount() {
    _mutex.lock();
    int c = _normalCount;
    _normalCount = 0;
    _mutex.unlock();
    return c;
}
