message(STATUS "Creating AppImage")
# TODO: https://github.com/AppImageCommunity/AppImageUpdate

set(APPDIR_PATH "${CMAKE_BINARY_DIR}/AppDir")
set(folderlistmodel_override "$ENV{QGC_QT6_FOLDERLISTMODEL_LIBRARY}")
if(NOT folderlistmodel_override STREQUAL "" AND NOT EXISTS "${folderlistmodel_override}")
    message(FATAL_ERROR "Qt FolderListModel override does not exist: ${folderlistmodel_override}")
endif()
set(APPIMAGETOOL_PATH "${CMAKE_BINARY_DIR}/appimagetool-x86_64.AppImage")
set(LD_PATH "${CMAKE_BINARY_DIR}/linuxdeploy-x86_64.AppImage")
# set(LD_APPIMAGEPLUGIN_PATH "${CMAKE_BINARY_DIR}/linuxdeploy-plugin-appimage-x86_64.AppImage")
# set(LD_QTPLUGIN_PATH "${CMAKE_BINARY_DIR}/linuxdeploy-plugin-qt-x86_64.AppImage")
# set(LD_GSTPLUGIN_PATH "${CMAKE_BINARY_DIR}/linuxdeploy-plugin-gstreamer.sh")
# set(LD_GTKPLUGIN_PATH "${CMAKE_BINARY_DIR}/linuxdeploy-plugin-gtk.sh")

if(NOT EXISTS "${APPIMAGETOOL_PATH}")
    file(DOWNLOAD https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage "${APPIMAGETOOL_PATH}")
    # file(DOWNLOAD https://github.com/probonopd/go-appimage/releases/download/832/appimagetool-823-x86_64.AppImage "${APPIMAGETOOL_PATH}") # TODO: Use Continuous Release
    execute_process(COMMAND chmod a+x "${APPIMAGETOOL_PATH}")
endif()
if(NOT EXISTS "${LD_PATH}")
    file(DOWNLOAD https://github.com/linuxdeploy/linuxdeploy/releases/download/continuous/linuxdeploy-x86_64.AppImage "${LD_PATH}")
    execute_process(COMMAND chmod a+x "${LD_PATH}")
endif()
# if(NOT EXISTS "${LD_APPIMAGEPLUGIN_PATH}")
#     file(DOWNLOAD https://github.com/linuxdeploy/linuxdeploy-plugin-appimage/releases/download/continuous/linuxdeploy-plugin-appimage-x86_64.AppImage "${LD_APPIMAGEPLUGIN_PATH}")
#     execute_process(COMMAND chmod a+x "${LD_APPIMAGEPLUGIN_PATH}")
# endif()
# if(NOT EXISTS "${LD_QTPLUGIN_PATH}")
#     file(DOWNLOAD https://github.com/linuxdeploy/linuxdeploy-plugin-qt/releases/download/continuous/linuxdeploy-plugin-qt-x86_64.AppImage "${LD_QTPLUGIN_PATH}")
#     execute_process(COMMAND chmod a+x "${LD_QTPLUGIN_PATH}")
# endif()
# if(NOT EXISTS "${LD_GTKPLUGIN_PATH}")
#     file(DOWNLOAD https://raw.githubusercontent.com/linuxdeploy/linuxdeploy-plugin-gtk/master/linuxdeploy-plugin-gtk.sh "${LD_GTKPLUGIN_PATH}")
#     execute_process(COMMAND chmod a+x "${LD_GTKPLUGIN_PATH}")
# endif()
# if(NOT EXISTS "${LD_GSTPLUGIN_PATH}")
#     file(DOWNLOAD https://raw.githubusercontent.com/linuxdeploy/linuxdeploy-plugin-gstreamer/master/linuxdeploy-plugin-gstreamer.sh "${LD_GSTPLUGIN_PATH}")
#     execute_process(COMMAND chmod a+x "${LD_GSTPLUGIN_PATH}")
# endif()

execute_process(COMMAND ${LD_PATH}
    --appdir ${APPDIR_PATH}
    --executable ${APPDIR_PATH}/usr/bin/QGroundControl
    --desktop-file ${APPDIR_PATH}/usr/share/applications/org.mavlink.qgroundcontrol.desktop
    --custom-apprun ${CMAKE_BINARY_DIR}/AppRun
    COMMAND_ERROR_IS_FATAL ANY)
# --exclude-library "libgst*"
# --plugin qt --plugin gtk --plugin gstreamer

if(NOT folderlistmodel_override STREQUAL "")
    # Deployment may copy the SDK library. Apply the downstream fix to AppDir only.
    file(REAL_PATH "${APPDIR_PATH}" appdir_root)
    set(versioned_model "${appdir_root}/usr/lib/libQt6LabsFolderListModel.so.6.8.3")
    file(REAL_PATH "${appdir_root}/usr/lib/libQt6LabsFolderListModel.so.6" model_soname_target)
    if(IS_SYMLINK "${versioned_model}" OR NOT EXISTS "${versioned_model}"
            OR NOT model_soname_target STREQUAL versioned_model)
        message(FATAL_ERROR "Unexpected Qt 6.8.3 FolderListModel layout in AppDir")
    endif()
    file(COPY_FILE "${folderlistmodel_override}" "${versioned_model}" ONLY_IF_DIFFERENT)
    message(STATUS "Staged downstream Qt 6.8.3 FolderListModel")
endif()

# A host path can still resolve on the builder. Check all links before packing.
if(NOT "$ENV{QGC_APPDIR_QT_PREFIX}" STREQUAL "")
    set(qgc_qt_prefix "$ENV{QGC_APPDIR_QT_PREFIX}")
endif()
if(qgc_qt_prefix)
    set(qgc_repair_args --qt-prefix "${qgc_qt_prefix}")
endif()
execute_process(
    COMMAND python3 "${CMAKE_CURRENT_LIST_DIR}/../deploy/linux/appdir_links.py"
            "${APPDIR_PATH}" ${qgc_repair_args}
    COMMAND_ERROR_IS_FATAL ANY)

set(ENV{ARCH} x86_64)
# set(ENV{VERSION} 5.0)
execute_process(COMMAND ${APPIMAGETOOL_PATH} ${APPDIR_PATH}
    COMMAND_ERROR_IS_FATAL ANY)
