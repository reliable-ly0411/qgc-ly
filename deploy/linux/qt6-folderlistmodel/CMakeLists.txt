# SPDX-License-Identifier: BSD-3-Clause
cmake_minimum_required(VERSION 3.21)
project(QtFolderListModelRebuild VERSION 6.8.3 LANGUAGES C CXX)
find_package(Qt6 6.8.3 EXACT CONFIG REQUIRED COMPONENTS BuildInternals Core Qml QmlModels)
qt_build_repo_begin()
add_subdirectory(src/labs/folderlistmodel)
qt_build_repo_end()
