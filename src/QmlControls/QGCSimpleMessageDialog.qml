/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

import QtQuick
import QtQuick.Layouts

import QGroundControl.Controls
import QGroundControl.ScreenTools

QGCPopupDialog {
    property alias  text:           label.text
    property var    acceptFunction: null        // Mainly used by MainRootWindow.showMessage to specify accept function in call
    property var    closeFunction:  null

    onAccepted: {
        if (acceptFunction) {
            acceptFunction()
        }
    }

    onClosed: {
        if (closeFunction) {
            closeFunction()
        }
    }

    ColumnLayout {
        QGCLabel {
            id:                     label
            readonly property bool hasPreformattedText: text.includes("<pre>")
            readonly property real defaultWidth: Math.max(mainWindow.width / (ScreenTools.isMobile ? 2 : 3), headerMinWidth)

            // Leave room for command lines before falling back to wrapping on narrow screens.
            Layout.preferredWidth:  hasPreformattedText
                                    ? Math.max(defaultWidth, Math.min(implicitWidth, mainWindow.width - 6 * _contentMargin, mainWindow.width * 0.6))
                                    : defaultWidth
            wrapMode:               hasPreformattedText ? Text.Wrap : Text.WordWrap
        }
    }
}
