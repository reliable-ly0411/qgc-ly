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

import QGroundControl.Palette
import QGroundControl.ScreenTools

RowLayout {
    id:                 control
    Layout.fillWidth:   true
    spacing:            ScreenTools.defaultFontPixelWidth * 2

    property var tileSet: null

    signal clicked

    QGCLabel {
        Layout.fillWidth:   true
        Layout.minimumWidth: 0
        wrapMode:           Text.Wrap
        text:               tileSet.defaultSet ? qsTr("Default Tile Set") : tileSet.name
    }

    QGCLabel {
        id:     sizeLabel
        Layout.fillWidth: true
        Layout.minimumWidth: 0
        horizontalAlignment: Text.AlignRight
        wrapMode: Text.Wrap
        text: tileSet.downloadStatus + (tileSet.totalTileCount > 0 ? qsTr(" (%1 tiles)").arg(tileSet.totalTileCountStr) : "")
    }

    Rectangle {
        width:   ScreenTools.defaultFontPixelHeight * 0.5
        height:  ScreenTools.defaultFontPixelHeight * 0.5
        radius:  width / 2
        color:   tileSet.complete ? "#31f55b" : "#fc5656"
        opacity: sizeLabel.text.length > 0 ? 1 : 0
    }

    QGCButton {
        text:       qsTr("Edit")
        onClicked:  control.clicked()
    }
}
