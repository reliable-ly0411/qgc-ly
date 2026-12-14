/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/


import QtQuick              2.3
import QtQuick.Controls     1.2
import QtQuick.Controls.Styles 1.4
import QtQuick.Layouts  1.2

import QGroundControl.FactSystem    1.0
import QGroundControl.FactControls  1.0
import QGroundControl.Palette       1.0
import QGroundControl.Controls      1.0
import QGroundControl.ScreenTools   1.0

Column {
    /// ListModel must contains elements which look like this:
    ///     ListElement {
    ///         title:          "Roll sensitivity"
    ///         description:    "Slide to the left to make roll control faster and more accurate. Slide to the right if roll oscillates or is too twitchy."
    ///         param:          "MC_ROLL_TC"
    ///         min:            0
    ///         max:            100
    ///         step:           1
    ///     }
    property ListModel sliderModel

    property real _margins:         ScreenTools.defaultFontPixelHeight
    property bool _loadComplete:    false

    Component.onCompleted: _loadComplete = true

    FactPanelController {
        id: controller
    }

    QGCPalette { id: palette; colorGroupEnabled: enabled }

    Column {
        id:                 sliderOuterColumn
        anchors.left:       parent.left
        anchors.right:      parent.right
        spacing:            _margins

        Repeater {
            id:     sliderRepeater
            model:  sliderModel

            Rectangle {
                id:                 sliderRect
                anchors.left:       parent.left
                anchors.right:      parent.right
                height:             sliderColumn.y + sliderColumn.height + _margins
                color:              palette.windowShade

                Column {
                    id:                 sliderColumn
                    anchors.margins:    _margins
                    anchors.left:       parent.left
                    anchors.right:      parent.right
                    anchors.top:        sliderRect.top

                    QGCLabel {
                        width:          parent.width
                        wrapMode:       Text.Wrap
                        text:           title
                        font.family:    ScreenTools.demiboldFontFamily
                    }
                    Item {
                        width: 1
                        height: _margins
                    }

                    Slider {
                        anchors.left:       parent.left
                        anchors.right:      parent.right
                        minimumValue:       min
                        maximumValue:       max
                        stepSize:           step
                        tickmarksEnabled:   true
                        value:              _fact.value
                        id:                 slider
                        property int handleWidth: 0

                        property Fact _fact: controller.getParameterFact(-1, param)

                        onValueChanged: {
                            if (_loadComplete && enabled) {
                                _fact.value = value
                            }
                        }

                        style: SliderStyle {
                            tickmarks: Repeater {
                                id: repeater
                                model: control.stepSize > 0 ? 1 + (control.maximumValue - control.minimumValue) / control.stepSize : 0
                                property int unused: get()
                                function get() {
                                    slider.handleWidth = styleData.handleWidth
                                    return 0
                                }

                                Rectangle {
                                    color: Qt.hsla(palette.text.hslHue, palette.text.hslSaturation, palette.text.hslLightness, 0.5)
                                    width: 2
                                    height: 4
                                    y: repeater.height
                                    x: styleData.handleWidth / 2 + index * ((repeater.width - styleData.handleWidth) / (repeater.count-1))
                                }
                            }
                        }
                    }

                    Item { // spacing
                        width: 1
                        height: 4
                    }

                    Item {
                        width: parent.width
                        height: endpointHeight + (stackValue ? currentValueLabel.height : 0)

                        readonly property bool stackEndpoints: leftValueLabel.width + rightValueLabel.width + _margins / 2 > width
                        readonly property real endpointHeight: Math.max(leftValueLabel.height, rightValueLabel.y + rightValueLabel.height)

                        readonly property real span: slider.maximumValue - slider.minimumValue
                        readonly property real handleCenter: slider.handleWidth / 2 + (span > 0
                            ? (slider.value - slider.minimumValue) / span * (slider.width - slider.handleWidth) : 0)
                        readonly property real minX: leftValueLabel.width + _margins / 2
                        readonly property real maxX: width - rightValueLabel.width - _margins / 2 - currentValueLabel.width
                        readonly property bool stackValue: currentValueLabel.visible && maxX < minX

                        QGCLabel {
                            id: leftValueLabel
                            text: slider.minimumValue
                        }
                        QGCLabel {
                            id: currentValueLabel
                            width: Math.min(implicitWidth, parent.width)
                            fontSizeMode: Text.HorizontalFit
                            visible: slider.value !== slider.minimumValue && slider.value !== slider.maximumValue
                            text: Math.round(slider._fact.value * 100000) / 100000
                            x: parent.stackValue ? (parent.width - width) / 2
                                                 : Math.max(parent.minX, Math.min(parent.maxX, parent.handleCenter - width / 2))
                            y: parent.stackValue ? parent.endpointHeight : 0
                        }
                        QGCLabel {
                            id: rightValueLabel
                            text: slider.maximumValue
                            y: parent.stackEndpoints ? leftValueLabel.height : 0
                            anchors.right: parent.right
                        }
                    }

                    QGCLabel {
                        text:           description
                        anchors.left:   parent.left
                        anchors.right:  parent.right
                        wrapMode:       Text.WordWrap
                    }
                }
            }
        }
    }
}
