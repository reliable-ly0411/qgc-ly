/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models

import QGroundControl
import QGroundControl.Controls
import QGroundControl.ScreenTools

// Label control whichs pop up a flight mode change menu when clicked
QGCLabel {
    id:     _root
    text:   _root.currentVehicle ? _flightModeLabel(_root.currentVehicle.flightMode, true) : qsTr("N/A", "No data to display")

    property var    currentVehicle:         QGroundControl.multiVehicleManager.activeVehicle
    property real   mouseAreaLeftMargin:    0

    readonly property string _flightModeLabelFormat: qsTranslate("APMFlightModeDisplay", "%1 (%2)")

    function _flightModeLabel(modeName, compact) {
        const format = _flightModeLabelFormat
        const name = currentVehicle ? currentVehicle.localizedAPMFlightModeName(modeName) : modeName
        return name === modeName ? modeName : format.arg(compact ? name + "\n" : name).arg(modeName)
    }

    // Leave room for the vehicle ID and instruments in the compact card.
    Layout.maximumWidth: ScreenTools.defaultFontPixelWidth * 11
    horizontalAlignment: Text.AlignHCenter
    wrapMode: Text.Wrap
    minimumPointSize: ScreenTools.defaultFontPointSize
    Layout.preferredHeight: contentHeight
    fontSizeMode: Text.HorizontalFit
    onCurrentVehicleChanged: flightModesMenu.close()

    Menu {
        id: flightModesMenu
        width: {
            let widest = implicitWidth
            for (let i = 0; i < count; ++i) {
                const item = itemAt(i)
                if (item && item.text !== item.modeKey) {
                    widest = Math.max(widest, item.implicitWidth + leftPadding + rightPadding)
                }
            }
            return widest
        }

        Instantiator {
            model: _root.currentVehicle && _root.currentVehicle.flightModeSetAvailable ? _root.currentVehicle.flightModes : []
            delegate: MenuItem {
                readonly property string modeKey: modelData
                text: _root._flightModeLabel(modeKey)
                onTriggered: _root.currentVehicle.flightMode = modeKey
            }
            onObjectAdded: (index, object) => flightModesMenu.insertItem(index, object)
            onObjectRemoved: (index, object) => flightModesMenu.removeItem(object)
        }
    }

    MouseArea {
        id:                 mouseArea
        visible:            currentVehicle && currentVehicle.flightModeSetAvailable
        anchors.leftMargin: mouseAreaLeftMargin
        anchors.fill:       parent
        onClicked:          flightModesMenu.popup((_root.width - flightModesMenu.width) / 2, _root.height)
    }
}
