#pragma once

#include <QCameraInfo>
#ifdef Q_OS_ANDROID
#include <QtAndroidExtras/QAndroidJniObject>
#include <sys/system_properties.h>
#include <cstring>
#endif

namespace QGCVideo {
inline QList<QCameraInfo> availableCameras()
{
#ifdef Q_OS_ANDROID
#if defined(__aarch64__)
    // Qt 5 camera discovery crashes under ARM64 translation on the x86_64
    // Android emulator, even with a synthetic camera. Only skip local capture
    // there. Native ARM64 devices and network video keep their normal paths.
    char hardware[PROP_VALUE_MAX] = {};
    char abi[PROP_VALUE_MAX] = {};
    __system_property_get("ro.hardware", hardware);
    __system_property_get("ro.product.cpu.abi", abi);
    if (std::strcmp(hardware, "ranchu") == 0 && std::strcmp(abi, "x86_64") == 0) {
        return {};
    }
#endif
    // The Qt 5 Android media plugin can crash during discovery on a device
    // without cameras. Query the same Android camera API before loading it.
    // Do not cache the count, since a USB camera can be connected later.
    const jint count = QAndroidJniObject::callStaticMethod<jint>(
        "android/hardware/Camera", "getNumberOfCameras", "()I");
    if (count == 0) {
        return {};
    }
#endif
    return QCameraInfo::availableCameras();
}
} // namespace QGCVideo
