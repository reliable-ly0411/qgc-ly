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

import QGroundControl               1.0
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
    implicitWidth:  {
        const minimum = background ? background.implicitWidth : 0
        if (!_bilingual || alternateText !== "")
            return Math.max(minimum, contentItem.implicitWidth + leftPadding + rightPadding + padding)
        // Offer a stable size across selections. Explicit widths and layout constraints still win.
        const preferred = _largestTextWidth + leftPadding + rightPadding + padding
        return Math.max(minimum, Math.min(preferred, _windowLimit))
    }
    implicitHeight: Math.max(background ? background.implicitHeight : 0,
                             Math.max(contentItem.implicitHeight, indicator ? indicator.implicitHeight : 0) + topPadding + bottomPadding)
    baselineOffset: contentItem.y + selectedLabel.baselineOffset
    leftPadding:    padding + (!control.mirrored || !indicator || !indicator.visible ? 0 : indicator.width + spacing)
    rightPadding:   padding + (control.mirrored || !indicator || !indicator.visible ? 0 : indicator.width)

    property bool   wrapSelection: false
    property bool   centeredLabel:  false
    property bool   sizeToContents: false
    property string alternateText:  ""
    property var    displayLabels:  [] // Optional labels in model order. textAt() still reads the model.

    property var    _qgcPal:            QGCPalette { colorGroupEnabled: enabled }
    property real   _largestTextWidth:  0
    property bool   _bilingual:         false
    readonly property bool _enhancedComboLanguage: typeof QGroundControl !== "undefined"
                                                  && QGroundControl.settingsManager.appSettings.qLocaleLanguage.rawValue === 10000
    readonly property real _popupMargin: 6
    readonly property real _windowLimit: control.Window.width > 0
                                        ? Math.max(0, control.Window.width - 2 * _popupMargin) : Infinity
    readonly property real _popupWidth: {
        const measured = _largestTextWidth + itemDelegateMetrics.leftPadding + itemDelegateMetrics.rightPadding
        const preferred = sizeToContents || _bilingual ? Math.max(control.width, measured) : control.width
        return Math.min(preferred, _windowLimit)
    }
    property bool   _onCompleted:       false

    FontMetrics {
        id:                 textMetrics
        font:               control.font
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

    // The model remains the source of textAt(), currentText and activation indices.
    // Static lists supply their English keys. Dynamic lists derive each key from its row.
    function bilingualOptions(keys, context) {
        if (!_enhancedComboLanguage || !model)
            return []
        const listModel = typeof model.get === "function"
        const length = listModel ? model.count : model.length
        const dynamic = typeof keys === "function"
        if (!dynamic && keys.length !== length)
            return []
        const labels = []
        for (let i = 0; i < length; ++i) {
            const row = listModel ? model.get(i) : model[i]
            const key = dynamic ? keys(row) : keys[i]
            const label = context ? qsTranslate(context, key) : (listModel ? row[textRole] : row)
            if (typeof label !== "string" || !key)
                return []
            labels.push(label === key || label.startsWith(key + " (") ? label : key + " (" + label + ")")
        }
        return labels
    }

    function _adjustSizeToContents() {
        if (!_onCompleted)
            return
        const labels = displayLabels
        const items = model
        let bilingual = false
        // Firmware labels and translated string models both use original (Chinese).
        // Avoid traversing arbitrary object models or large file lists to infer a layout.
        const options = labels.length ? labels : items
        const count = labels.length || (items && items.length ? items.length : 0)
        const limit = (labels.length || sizeToContents) ? count : Math.min(count, 64)
        if (_enhancedComboLanguage && delegate === defaultItemDelegate && options && (labels.length || !textRole)) {
            const optionCount = Math.min(limit, options.length)
            for (let i = 0; i < optionCount; ++i) {
                const option = options[i]
                if (typeof option === "string" && / \([^\n]*[\u3400-\u9fff].*\)$/.test(option)) {
                    bilingual = true
                    break
                }
            }
        }
        let largest = 0
        if ((sizeToContents || bilingual) && items) {
            for (let i = 0; i < limit; ++i) {
                const label = i < labels.length ? labels[i] : (textRole ? items[i][textRole] : items[i])
                largest = Math.max(largest, bilingual ? textMetrics.advanceWidth(label)
                                                      : textMetrics.boundingRect(label).width)
            }
        }
        _largestTextWidth = Math.ceil(largest)
        _bilingual = bilingual
    }

    onModelChanged: Qt.callLater(_adjustSizeToContents)
    onSizeToContentsChanged: Qt.callLater(_adjustSizeToContents)
    onFontChanged: Qt.callLater(_adjustSizeToContents)
    onDisplayLabelsChanged: Qt.callLater(_adjustSizeToContents)
    on_EnhancedComboLanguageChanged: Qt.callLater(_adjustSizeToContents)
    onTextRoleChanged: Qt.callLater(_adjustSizeToContents)
    onDelegateChanged: Qt.callLater(_adjustSizeToContents)

    Component.onCompleted: {
        _onCompleted = true
        Qt.callLater(_adjustSizeToContents)
    }

    // The items in the popup
    delegate: defaultItemDelegate
    Component {
        id: defaultItemDelegate
        ItemDelegate {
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
            wrapMode:                   control.wrapSelection ? Text.Wrap : Text.NoWrap
            elide:                      control.wrapSelection ? Text.ElideNone : Text.ElideRight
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
