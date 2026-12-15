/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/


import QtQuick                              2.11
import QtQuick.Controls                     2.4

import QGroundControl                       1.0
import QGroundControl.Controls              1.0
import QGroundControl.MultiVehicleManager   1.0
import QGroundControl.ScreenTools           1.0
import QGroundControl.Palette               1.0

//-------------------------------------------------------------------------
//-- Mode Indicator
QGCComboBox {
    anchors.verticalCenter: parent.verticalCenter
    alternateText:          _activeVehicle ? _flightModeLabel(_activeVehicle.flightMode) : ""
    model:                  _flightModes
    displayLabels:          _flightModes.map(_flightModeLabel)
    font.pointSize:         ScreenTools.mediumFontPointSize
    currentIndex:           _reportedModeIndex()
    sizeToContents:         true

    property bool showIndicator: true

    property var _activeVehicle:    QGroundControl.multiVehicleManager.activeVehicle
    property var _flightModes:      _activeVehicle ? _activeVehicle.flightModes : [ ]

    readonly property string _flightModeLabelFormat: qsTranslate("APMFlightModeDisplay", "%1 (%2)")

    function _flightModeLabel(modeName) {
        const format = _flightModeLabelFormat
        const name = _activeVehicle ? _activeVehicle.localizedAPMFlightModeName(modeName) : modeName
        return name === modeName ? modeName : format.arg(name).arg(modeName)
    }

    function _reportedModeIndex() {
        return _activeVehicle ? _flightModes.indexOf(_activeVehicle.flightMode) : -1
    }

    onActivated: {
        _activeVehicle.flightMode = _flightModes[index]
        // Selection is a request. Keep highlighting the reported mode until it changes.
        currentIndex = Qt.binding(_reportedModeIndex)
    }
}
