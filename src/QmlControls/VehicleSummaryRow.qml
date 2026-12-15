import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import QGroundControl.ScreenTools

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

        ToolTip.visible:        valueHover.hovered && truncated
        ToolTip.text:           valueLabel.text
        ToolTip.delay:          400
        HoverHandler {
            id:                 valueHover
            enabled:            !ScreenTools.isMobile && valueLabel.truncated
            blocking:           false
        }
    }
}
