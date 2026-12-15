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

import QGroundControl
import QGroundControl.Controls
import QGroundControl.FactSystem
import QGroundControl.MultiVehicleManager
import QGroundControl.ScreenTools
import QGroundControl.Palette

TextArea {
    id:                     messageText
    Layout.preferredWidth:  ScreenTools.defaultFontPixelWidth * 50
    height:                 contentHeight
    readOnly:               true
    textFormat:             TextEdit.RichText
    color:                  qgcPal.text
    placeholderText:        qsTr("No Messages")
    placeholderTextColor:   qgcPal.text
    padding:                0
    // On touch screens the clear target extends beyond the icon into the text area.
    rightPadding:           clearButton.visible ? clearButton.width - clearArea.x + ScreenTools.defaultFontPixelWidth : 0
    wrapMode:               TextEdit.Wrap

    property bool noMessages: messageText.length === 0

    property var _fact: null

    function formatMessage(message) {
        // Preserve firmware whitespace in copied text while allowing long lines to wrap.
        const style = "; font: " + (ScreenTools.defaultFontPointSize.toFixed(0) - 1) + "pt monospace; white-space: pre-wrap;"
        return message.replace(/<#[EI]>/g, "color: " + qgcPal.warningText + style)
                      .replace(/<#N>/g, "color: " + qgcPal.text + style)
    }

    readonly property var messageVehicle: _activeVehicle
    onMessageVehicleChanged: {
        refreshMessages()
        if (messageVehicle) {
            messageVehicle.resetAllMessages()
        }
    }

    function refreshMessages() {
        messageText.text = messageVehicle ? formatMessage(messageVehicle.formattedMessages) : ""
    }

    Connections {
        target: messageVehicle
        function onNewFormattedMessage(formattedMessage) { messageText.insert(0, formatMessage(formattedMessage)) }
        function onFormattedMessagesChanged() { messageText.refreshMessages() }
    }

    // Rich-text spans retain their inline color until the document is rebuilt.
    Connections {
        target: qgcPal
        function onPaletteChanged() { messageText.refreshMessages() }
    }

    FactPanelController {
        id: controller
    }

    onLinkActivated: (link) => {
        if (link.startsWith('param://')) {
            var paramName = link.substr(8);
            _fact = controller.getParameterFact(-1, paramName, true)
            if (_fact != null) {
                paramEditorDialogComponent.createObject(mainWindow).open()
            }
        } else {
            Qt.openUrlExternally(link);
        }
    }

    Component {
        id: paramEditorDialogComponent

        ParameterEditorDialog {
            title:          qsTr("Edit Parameter")
            fact:           messageText._fact
            destroyOnClose: true
        }
    }

    Rectangle {
        id:              clearButton
        anchors.right:   parent.right
        anchors.top:     parent.top
        width:                      ScreenTools.defaultFontPixelHeight * 1.25
        height:                     width
        radius:                     width / 2
        color:                      QGroundControl.globalPalette.button
        border.color:               QGroundControl.globalPalette.buttonText
        visible:                    !noMessages

        QGCColoredImage {
            anchors.margins:    ScreenTools.defaultFontPixelHeight * 0.25
            anchors.centerIn:   parent
            anchors.fill:       parent
            sourceSize.height:  height
            source:             "/res/TrashDelete.svg"
            fillMode:           Image.PreserveAspectFit
            mipmap:             true
            smooth:             true
            color:              qgcPal.text
        }

        QGCMouseArea {
            id: clearArea
            fillItem: parent
            onClicked: {
                _activeVehicle.clearMessages()
                messageText.refreshMessages()
                mainWindow.closeIndicatorDrawer()
            }
        }
    }
}
