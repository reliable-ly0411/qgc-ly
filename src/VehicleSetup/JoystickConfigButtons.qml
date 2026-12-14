/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

import QtQuick                      2.11
import QtQuick.Controls             2.4
import QtQuick.Dialogs              1.3
import QtQuick.Layouts              1.11

import QGroundControl               1.0
import QGroundControl.Palette       1.0
import QGroundControl.Controls      1.0
import QGroundControl.ScreenTools   1.0
import QGroundControl.Controllers   1.0
import QGroundControl.FactSystem    1.0
import QGroundControl.FactControls  1.0

ColumnLayout {
    width:                  availableWidth
    spacing:                ScreenTools.defaultFontPixelHeight
    
    readonly property bool _supportsJSButton: !!globals.activeVehicle && !!globals.activeVehicle.supportsJSButton
    readonly property var _actionLabels: {
        if (!_activeJoystick) {
            return []
        }
        const keys = _activeJoystick.builtInActionKeys
        return _activeJoystick.assignableActionTitles.map(function(title, i) {
            return keys[i] ? qsTranslate("JoystickActionDisplay", keys[i]) : title
        })
    }

    Connections {
        target: _activeJoystick
        onRawButtonPressedChanged: (index, pressed) => {
            if (buttonActionRepeater.itemAt(index)) {
                buttonActionRepeater.itemAt(index).pressed = pressed
            }
            if (jsButtonActionRepeater.itemAt(index)) {
                jsButtonActionRepeater.itemAt(index).pressed = pressed
            }
        }
    }

    ColumnLayout {
        id:         flowColumn
        width:      parent.width
        spacing:    ScreenTools.defaultFontPixelHeight

        // Note for reminding the use of multiple buttons for the same action
        QGCLabel {
            Layout.preferredWidth:  parent.width
            wrapMode:               Text.WordWrap
            text:                   qsTr(" Multiple buttons that have the same action must be pressed simultaneously to invoke the action.")
        }
        
        Flow {
            id:                     buttonFlow
            Layout.preferredWidth:  parent.width
            spacing:                ScreenTools.defaultFontPixelWidth
            visible:                !_supportsJSButton
            Repeater {
                id:             buttonActionRepeater
                model:          _activeJoystick && !_supportsJSButton ? Math.min(_activeJoystick.totalButtonCount, _maxButtons) : 0
                Row {
                    spacing:    ScreenTools.defaultFontPixelWidth
                    property bool pressed
                    property var  currentAssignableAction: _activeJoystick ? _activeJoystick.assignableActions.get(buttonActionCombo.currentIndex) : null
                    Rectangle {
                        anchors.verticalCenter:     parent.verticalCenter
                        width:                      ScreenTools.defaultFontPixelHeight * 1.5
                        height:                     width
                        border.width:               1
                        border.color:               qgcPal.text
                        color:                      pressed ? qgcPal.buttonHighlight : qgcPal.button
                        QGCLabel {
                            anchors.fill:           parent
                            color:                  pressed ? qgcPal.buttonHighlightText : qgcPal.buttonText
                            horizontalAlignment:    Text.AlignHCenter
                            verticalAlignment:      Text.AlignVCenter
                            text:                   modelData
                        }
                    }
                    QGCComboBox {
                        id:                         buttonActionCombo
                        width:                      ScreenTools.defaultFontPixelWidth * 26
                        model:                      _activeJoystick ? _activeJoystick.assignableActionTitles : []
                        displayLabels:              _actionLabels
                        sizeToContents:             true

                        function _findCurrentButtonAction() {
                            if(_activeJoystick) {
                                currentIndex = _activeJoystick.getButtonActionIndex(modelData)
                            }
                        }

                        Component.onCompleted:  _findCurrentButtonAction()
                        onModelChanged:         _findCurrentButtonAction()
                        onActivated:            _activeJoystick.setButtonActionAt(modelData, index)
                    }
                    QGCCheckBox {
                        id:                         repeatCheck
                        text:                       qsTr("Repeat")
                        enabled:                    !!currentAssignableAction && !!_activeJoystick && _activeJoystick.calibrated && currentAssignableAction.canRepeat
                        onClicked: {
                            _activeJoystick.setButtonRepeat(modelData, checked)
                        }
                        Component.onCompleted: {
                            if(_activeJoystick) {
                                checked = _activeJoystick.getButtonRepeat(modelData)
                            }
                        }
                        anchors.verticalCenter:     parent.verticalCenter
                    }
                    Item {
                        width:                      ScreenTools.defaultFontPixelWidth * 2
                        height:                     1
                    }
                }
            }
        }
    }
    Column {
        id:         buttonCol
        width:      parent.width
        visible:    _supportsJSButton
        spacing:    ScreenTools.defaultFontPixelHeight / 3
        Row {
            spacing: ScreenTools.defaultFontPixelWidth
            QGCLabel {
                horizontalAlignment:    Text.AlignHCenter
                width:                  ScreenTools.defaultFontPixelHeight * 1.5
                text:                   qsTr("#")
            }
            QGCLabel {
                width:                  ScreenTools.defaultFontPixelWidth * 26
                text:                   qsTr("Function: ")
            }
            QGCLabel {
                width:                  ScreenTools.defaultFontPixelWidth * 26
                visible:                _supportsJSButton
                text:                   qsTr("Shift Function: ")
            }
        }
        Repeater {
            id:     jsButtonActionRepeater
            model:  _activeJoystick && _supportsJSButton ? Math.min(_activeJoystick.totalButtonCount, _maxButtons) : 0

            Row {
                spacing: ScreenTools.defaultFontPixelWidth
                visible: _supportsJSButton
                property var parameterName: `BTN${index}_FUNCTION`
                property var parameterShiftName: `BTN${index}_SFUNCTION`
                property bool hasFirmwareSupport: controller.parameterExists(-1, parameterName)

                property bool pressed
                property var  currentAssignableAction: _activeJoystick ? _activeJoystick.assignableActions.get(buttonActionCombo.currentIndex) : null

                Rectangle {
                    anchors.verticalCenter:     parent.verticalCenter
                    width:                      ScreenTools.defaultFontPixelHeight * 1.5
                    height:                     width
                    border.width:               1
                    border.color:               qgcPal.text
                    color:                      pressed ? qgcPal.buttonHighlight : qgcPal.button


                    QGCLabel {
                        anchors.fill:           parent
                        color:                  pressed ? qgcPal.buttonHighlightText : qgcPal.buttonText
                        horizontalAlignment:    Text.AlignHCenter
                        verticalAlignment:      Text.AlignVCenter
                        text:                   modelData
                    }
                }

                QGCComboBox {
                    id:                         buttonActionCombo
                    width:                      ScreenTools.defaultFontPixelWidth * 26
                    property Fact fact:         controller.parameterExists(-1, parameterName) ? controller.getParameterFact(-1, parameterName) : null
                    property Fact fact_shift:   controller.parameterExists(-1, parameterShiftName) ? controller.getParameterFact(-1, parameterShiftName) : null
                    property var factOptions:   fact ? fact.rawEnumStrings : []
                    property var qgcActions:    _activeJoystick ? _activeJoystick.assignableActionTitles.filter(
                        function(s) {
                            return [
                                s.includes("Camera")
                                , s.includes("Stream")
                                , s.includes("Stream")
                                , s.includes("Zoom")
                                , s.includes("Gimbal")
                                , s.includes("No Action")
                            ].some(Boolean)
                        }
                    ) : []

                    model:                      [...qgcActions, ...factOptions]
                    // The existing filter selects by raw title. Keep each occurrence's original index.
                    displayLabels: {
                        const titles = _activeJoystick ? _activeJoystick.assignableActionTitles : []
                        return _actionLabels.filter(function(label, i) {
                            return qgcActions.indexOf(titles[i]) !== -1
                        }).concat(fact ? Array.from(fact.enumStrings) : [])
                    }
                    property var isFwAction:    currentIndex >= qgcActions.length
                    sizeToContents: true

                    function _clearLocalAction() {
                        // Firmware and local actions are processed independently. Clear only a real assignment.
                        const action = _activeJoystick.getButtonAction(modelData)
                        if (action && action !== _activeJoystick.disabledActionName) {
                            _activeJoystick.setButtonAction(modelData, _activeJoystick.disabledActionName)
                        }
                    }

                    function _findCurrentButtonAction() {
                        if (_activeJoystick && _supportsJSButton) {
                            if (fact && fact.value > 0) {
                                const selected = fact.enumIndex
                                currentIndex = selected >= 0 ? qgcActions.length + selected : -1
                                _clearLocalAction()
                            } else {
                                currentIndex = qgcActions.indexOf(_activeJoystick.buttonActions[modelData])
                            }
                        }
                    }

                    Component.onCompleted:  _findCurrentButtonAction()
                    onModelChanged:         _findCurrentButtonAction()
                    onActivated: function(optionIndex) {
                        if (!_activeJoystick || !_supportsJSButton || optionIndex < 0 || optionIndex >= count) return

                        // Firmware and QGC titles can coincide. Route by the original index.
                        if (optionIndex >= qgcActions.length) {
                            const firmwareIndex = optionIndex - qgcActions.length
                            if (!fact || firmwareIndex >= fact.enumValues.length) return
                            fact.enumIndex = firmwareIndex
                            _clearLocalAction()
                        } else {
                            const action = qgcActions[optionIndex]
                            if (action === _activeJoystick.disabledActionName) {
                                _clearLocalAction()
                            } else {
                                _activeJoystick.setButtonAction(modelData, action)
                            }
                            if (fact && fact.value !== 0) fact.value = 0
                            if (fact_shift && fact_shift.value !== 0) fact_shift.value = 0
                        }
                    }
                }
                QGCCheckBox {
                    id:                         repeatCheck
                    text:                       qsTr("Repeat")
                    enabled:                    !!currentAssignableAction && !!_activeJoystick && _activeJoystick.calibrated && currentAssignableAction.canRepeat
                    visible:                    !_supportsJSButton

                    onClicked: {
                        _activeJoystick.setButtonRepeat(modelData, checked)
                    }
                    Component.onCompleted: {
                        if(_activeJoystick) {
                            checked = _activeJoystick.getButtonRepeat(modelData)
                        }
                    }
                    anchors.verticalCenter:     parent.verticalCenter
                }
                Item {
                    width:                      ScreenTools.defaultFontPixelWidth * 2
                    height:                     1
                }

                FactComboBox {
                    id:         shiftJSButtonActionCombo
                    width:      ScreenTools.defaultFontPixelWidth * 26
                    fact:       controller.parameterExists(-1, parameterShiftName) ? controller.getParameterFact(-1, parameterShiftName) : null;
                    model:      fact ? fact.rawEnumStrings : []
                    displayLabels: fact ? fact.enumStrings : []
                    indexModel: false
                    visible:    !!fact && buttonActionCombo.isFwAction
                    sizeToContents: true
                }

                QGCLabel {
                    text:                   qsTr("QGC functions do not support shift actions")
                    width:                  ScreenTools.defaultFontPixelWidth * 15
                    visible:                hasFirmwareSupport && !buttonActionCombo.isFwAction
                    anchors.verticalCenter: parent.verticalCenter
                }
                QGCLabel {
                    text:                   qsTr("No firmware support")
                    width:                  ScreenTools.defaultFontPixelWidth * 15
                    visible:                !hasFirmwareSupport
                    anchors.verticalCenter: parent.verticalCenter
                }
            }
        }
    }
}


