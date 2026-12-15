import QtQuick          2.3
import QtQuick.Controls 2.4
import QtQuick.Layouts  1.2

import QGroundControl.ScreenTools 1.0

RowLayout {
    property string labelText: "Label"
    property string valueText: "value"

    width: parent.width

    QGCLabel {
        id:     label
        text:   labelText
    }
    QGCLabel {
        id:                     valueLabel
        text:                   valueText
        elide:                  Text.ElideRight
        horizontalAlignment:    Text.AlignRight
        Layout.fillWidth:       true

        // A shared attached tooltip can retain the previous value during its delay.
        ToolTip {
            delay:   400
            text:    valueLabel.text
            visible: hover.containsMouse && valueLabel.truncated
        }

        MouseArea {
            id:              hover
            anchors.fill:    parent
            acceptedButtons: Qt.NoButton
            hoverEnabled:    !ScreenTools.isMobile
        }
    }
}
