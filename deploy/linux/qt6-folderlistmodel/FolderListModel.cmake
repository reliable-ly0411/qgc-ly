# Copyright (C) 2022 The Qt Company Ltd.
# SPDX-License-Identifier: BSD-3-Clause
qt_internal_add_qml_module(LabsFolderListModel
    URI Qt.labs.folderlistmodel
    VERSION "${PROJECT_VERSION}"
    PAST_MAJOR_VERSIONS 1 2
    RESOURCE_PREFIX /qt-project.org/imports
    NO_PLUGIN
    DEPENDENCIES QtQml.Models/auto
    SOURCES
        fileinfothread.cpp fileinfothread_p.h
        fileproperty_p.h
        qquickfolderlistmodel.cpp qquickfolderlistmodel_p.h
        qquickfolderlistmodelglobal_p.h
    DEFINES QT_BUILD_LABSFOLDERMODEL_LIB
    PUBLIC_LIBRARIES Qt::CorePrivate Qt::QmlPrivate Qt::QmlModelsPrivate
)
if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    set_target_properties(LabsFolderListModel PROPERTIES
        BUILD_WITH_INSTALL_RPATH TRUE
        INSTALL_RPATH "$ORIGIN"
    )
endif()
