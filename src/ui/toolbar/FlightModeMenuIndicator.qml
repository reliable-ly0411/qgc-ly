/****************************************************************************
 *
 * (c) 2009-2022 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

import QtQuick 2.11
import QtQuick.Layouts 1.11

import QGroundControl 1.0
import QGroundControl.Controls 1.0
import QGroundControl.MultiVehicleManager 1.0
import QGroundControl.ScreenTools 1.0
import QGroundControl.Palette 1.0

Item {
    id:                     _root
    Layout.preferredWidth:  rowLayout.width

    property real fontPointSize: ScreenTools.largeFontPointSize
    property var activeVehicle: QGroundControl.multiVehicleManager.activeVehicle

    readonly property string _flightModeLabelFormat: qsTranslate("APMFlightModeDisplay", "%1 (%2)")

    function _flightModeLabel(vehicle, modeName) {
        // Depend on the translated format even while showing an untranslated mode name.
        const format = _flightModeLabelFormat
        if (vehicle && vehicle.px4Firmware) {
            return vehicle.px4FlightModeLabel(modeName, format, false)
        }
        const name = vehicle.localizedAPMFlightModeName(modeName)
        return name === modeName ? modeName : format.arg(name).arg(modeName)
    }

    Component {
        id: flightModeMenu

        Rectangle {
            width: flickable.width + (ScreenTools.defaultFontPixelWidth * 2)
            height: Math.min(mainWindow.contentItem.height - 2 * indicatorPopup.padding,
                             Math.ceil(mainLayout.height) + 2 * ScreenTools.defaultFontPixelWidth)
            radius: ScreenTools.defaultFontPixelHeight * 0.5
            color: qgcPal.window
            border.color: qgcPal.text

            QGCFlickable {
                id: flickable
                anchors.margins: ScreenTools.defaultFontPixelWidth
                anchors.top: parent.top
                anchors.left: parent.left
                width: mainLayout.width
                height: Math.max(0, Math.min(parent.height, indicatorPopup.availableHeight) - 2 * anchors.margins)
                flickableDirection: Flickable.VerticalFlick
                contentHeight: Math.ceil(mainLayout.height)
                contentWidth: mainLayout.width

                // The shared popup is positioned only when loaded. A wider model can arrive later.
                property bool positioned: false
                Component.onCompleted: Qt.callLater(function() { positioned = true })
                readonly property real availableWidth: Math.max(1, mainWindow.contentItem.width
                    - (positioned ? Math.max(0, indicatorPopup.x) : 0)
                    - 2 * indicatorPopup.padding - 3 * ScreenTools.defaultFontPixelWidth)

                ColumnLayout {
                    id: mainLayout
                    spacing: ScreenTools.defaultFontPixelWidth / 2

                    Repeater {
                        model: activeVehicle ? activeVehicle.flightModes : []
                        onModelChanged: {
                            flickable.cancelFlick()
                            flickable.contentY = 0
                        }

                        QGCButton {
                            id: modeButton
                            Layout.minimumWidth: 0
                            Layout.maximumWidth: flickable.availableWidth
                            contentItem: QGCLabel {
                                text: modeButton.text
                                color: modeButton._showHighlight ? qgcPal.buttonHighlightText : qgcPal.buttonText
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                wrapMode: Text.Wrap
                            }
                            _showHighlight: pressed || hovered || (!!activeVehicle && activeVehicle.flightMode === modelData)
                            text: _flightModeLabel(activeVehicle, modelData)
                            Layout.fillWidth: true
                            onClicked: {
                                activeVehicle.flightMode = modelData
                                mainWindow.hideIndicatorPopup()
                            }
                        }
                    }
                }
            }
        }
    }

    RowLayout {
        id:         rowLayout
        spacing:    0
        height:     parent.height

        QGCColoredImage {
            id:         flightModeIcon
            width:      ScreenTools.defaultFontPixelWidth * 2
            height:     ScreenTools.defaultFontPixelHeight * 0.75
            fillMode:   Image.PreserveAspectFit
            mipmap:     true
            color:      qgcPal.text
            source:     "/qmlimages/FlightModesComponentIcon.png"
            Layout.alignment:   Qt.AlignVCenter
        }

        Item {
            Layout.preferredWidth:  ScreenTools.defaultFontPixelWidth / 2
            height:                 1
        }

        QGCLabel {
            text:               activeVehicle ? _flightModeLabel(activeVehicle, activeVehicle.flightMode) : qsTr("N/A", "No data to display")
            font.pointSize:     fontPointSize
            Layout.alignment:   Qt.AlignVCenter
        }
    }

    QGCMouseArea {
        anchors.fill:   parent
        onClicked:      mainWindow.showIndicatorPopup(_root, flightModeMenu)
    }
}
