#pragma once

#include <QCameraInfo>
#ifdef Q_OS_ANDROID
#include <QtAndroidExtras/QAndroidJniObject>
#endif

namespace QGCVideo {
inline QList<QCameraInfo> availableCameras()
{
#ifdef Q_OS_ANDROID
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
