import QtQuick
import QtQuick.Controls
import Qt5Compat.GraphicalEffects

import QtQuick.Controls.impl as Impl

Item {
    property color color: "white"   // Image color

    property alias asynchronous:        image.asynchronous
    property alias cache:               image.cache
    property alias fillMode:            image.fillMode
    property alias horizontalAlignment: image.horizontalAlignment
    property alias mirror:              image.mirror
    property alias paintedHeight:       image.paintedHeight
    property alias paintedWidth:        image.paintedWidth
    property alias progress:            image.progress
    property alias mipmap:              image.mipmap
    property alias source:              image.source
    property alias sourceSize:          image.sourceSize
    property alias status:              image.status
    property alias verticalAlignment:   image.verticalAlignment

    width:  image.width
    height: image.height

    Image {
        id:                 image
        smooth:             true
        mipmap:             true
        antialiasing:       true
        visible:            false
        fillMode:           Image.PreserveAspectFit
        anchors.fill:       parent
        sourceSize.height:  height
    }

    // The software scene graph cannot draw the shader used by ColorOverlay.
    readonly property bool _softwareRenderer: GraphicsInfo.api === GraphicsInfo.Software

    Impl.IconImage {
        anchors.fill:        image
        visible:             parent._softwareRenderer
        source:              parent._softwareRenderer ? image.source : ""
        sourceSize:          image.sourceSize
        color:               parent.color
        fillMode:            image.fillMode
        mirror:              image.mirror
        horizontalAlignment: image.horizontalAlignment
        verticalAlignment:   image.verticalAlignment
        asynchronous:        image.asynchronous
        cache:               image.cache
        smooth:              image.smooth
    }

    ColorOverlay {
        visible:            !parent._softwareRenderer
        anchors.fill:       image
        source:             image
        color:              parent.color
    }
}
