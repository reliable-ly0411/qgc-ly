/****************************************************************************
 *
 * (c) 2009-2020 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/

import QtQuick                  2.11
import QtQuick.Window           2.3
import QtQuick.Controls         2.4
import QtQuick.Controls.impl    2.4
import QtQuick.Templates        2.4 as T

import QGroundControl.ScreenTools   1.0
import QGroundControl.Palette       1.0
import QGroundControl.Controls      1.0

T.ComboBox {
    id:             control
    hoverEnabled:   !ScreenTools.isMobile
    padding:        ScreenTools.comboBoxPadding
    spacing:        ScreenTools.defaultFontPixelWidth
    font.pointSize: ScreenTools.defaultFontPointSize
    font.family:    ScreenTools.normalFontFamily
    implicitWidth:  Math.max(background ? background.implicitWidth : 0,
                             contentItem.implicitWidth + leftPadding + rightPadding + padding)
    implicitHeight: Math.max(background ? background.implicitHeight : 0,
                             Math.max(contentItem.implicitHeight, indicator ? indicator.implicitHeight : 0) + topPadding + bottomPadding)
    baselineOffset: contentItem.y + selectedLabel.baselineOffset
    leftPadding:    padding + (!control.mirrored || !indicator || !indicator.visible ? 0 : indicator.width + spacing)
    rightPadding:   padding + (control.mirrored || !indicator || !indicator.visible ? 0 : indicator.width)

    property bool   centeredLabel:  false
    property bool   sizeToContents: false
    property string alternateText:  ""
    property var    displayLabels:  [] // Optional labels in model order. textAt() still reads the model.

    property var    _qgcPal:            QGCPalette { colorGroupEnabled: enabled }
    property real   _largestTextWidth:  0
    readonly property real _popupMargin: 6
    readonly property real _popupWidth: {
        const measured = Math.ceil(_largestTextWidth) + itemDelegateMetrics.leftPadding + itemDelegateMetrics.rightPadding
        const preferred = sizeToContents ? Math.max(control.width, measured) : control.width
        return control.Window.width > 0 ? Math.min(preferred, Math.max(0, control.Window.width - 2 * _popupMargin)) : preferred
    }
    property bool   _onCompleted:       false

    TextMetrics {
        id:                 textMetrics
        font.family:        control.font.family
        font.pointSize:     control.font.pointSize
    }

    ItemDelegate {
        id:             itemDelegateMetrics
        visible:        false
        font.family:    control.font.family
        font.pointSize: control.font.pointSize
    }

    function _itemLabel(index, text) {
        return index >= 0 && index < displayLabels.length ? displayLabels[index] : text
    }

    function _adjustSizeToContents() {
        if (_onCompleted && sizeToContents && model) {
            _largestTextWidth = 0
            for (var i = 0; i < model.length; i++){
                textMetrics.text = _itemLabel(i, model[i])
                _largestTextWidth = Math.max(textMetrics.width, _largestTextWidth)
            }
        }
    }

    onModelChanged: _adjustSizeToContents()
    onSizeToContentsChanged: _adjustSizeToContents()
    onFontChanged: _adjustSizeToContents()
    onDisplayLabelsChanged: _adjustSizeToContents()

    Component.onCompleted: {
        _onCompleted = true
        _adjustSizeToContents()
    }

    // The items in the popup
    delegate: ItemDelegate {
        width:  _popupWidth
        // Preserve single-line spacing while allowing a wrapped option to grow.
        topPadding: Math.round(popupItemMetrics.height * 0.375)
        bottomPadding: topPadding
        height: contentItem.implicitHeight + topPadding + bottomPadding

        property string _text: control._itemLabel(index, control.textRole
                                                  ? (Array.isArray(control.model) ? modelData[control.textRole] : model[control.textRole])
                                                  : modelData)

        TextMetrics {
            id:             popupItemMetrics
            font:           control.font
            text:           _text
        }

        contentItem: Text {
            wrapMode:               Text.Wrap
            text:                   _text
            font:                   control.font
            color:                  control.currentIndex === index ? _qgcPal.buttonHighlightText : _qgcPal.buttonText
            verticalAlignment:      Text.AlignVCenter
        }

        background: Rectangle {
            color:                  control.currentIndex === index ? _qgcPal.buttonHighlight : _qgcPal.button
        }

        highlighted:                control.highlightedIndex === index
    }

    indicator: QGCColoredImage {
        anchors.rightMargin:    control.padding
        anchors.right:          parent.right
        anchors.verticalCenter: parent.verticalCenter
        height:                 ScreenTools.defaultFontPixelWidth
        width:                  height
        source:                 "/qmlimages/arrow-down.png"
        color:                  _qgcPal.text
    }

    // The label of the button
    contentItem: Item {
        implicitWidth:                  selectedLabel.implicitWidth
        implicitHeight:                 selectedLabel.implicitHeight

        QGCLabel {
            id:                         selectedLabel
            anchors.verticalCenter:     parent.verticalCenter
            width:                      parent.width
            elide:                      Text.ElideRight
            horizontalAlignment:        control.centeredLabel ? Text.AlignHCenter : Text.AlignLeft
            ToolTip.visible:            control.hovered && truncated && !control.popup.visible
            ToolTip.text:               selectedLabel.text
            ToolTip.delay:              400
            text:                       control.alternateText === "" ? control._itemLabel(control.currentIndex, control.currentText) : control.alternateText
            font:                       control.font
            color:                      _qgcPal.text
        }
    }

    background: Rectangle {
        implicitWidth:  ScreenTools.implicitComboBoxWidth
        implicitHeight: ScreenTools.implicitComboBoxHeight
        color:          _qgcPal.window
        border.color:   _qgcPal.text
    }

    popup: T.Popup {
        y:              control.height
        width:          _popupWidth
        height:         Math.min(contentItem.implicitHeight, control.Window.height - topMargin - bottomMargin)
        margins:        control._popupMargin
        onOpened: Qt.callLater(function() {
            // Delegate heights can change when a translated list is reopened.
            if (control.popup.visible && control.highlightedIndex >= 0) {
                const list = control.popup.contentItem
                list.forceLayout()
                list.positionViewAtIndex(control.highlightedIndex, ListView.Center)
            }
        })

        contentItem: ListView {
            clip:                   true
            implicitHeight:         contentHeight
            model:                  control.delegateModel
            currentIndex:           control.highlightedIndex
            highlightMoveDuration:  0

            Rectangle {
                z:              10
                width:          parent.width
                height:         parent.height
                color:          "transparent"
                border.color:   _qgcPal.text
            }

            T.ScrollIndicator.vertical: ScrollIndicator { }
        }

        background: Rectangle {
            color: control.palette.window
        }
    }
}
