import QtQuick
import QtQuick.Controls

import QGroundControl.FactSystem
import QGroundControl.Palette
import QGroundControl.Controls

QGCComboBox {
    property Fact fact: Fact { }
    property bool indexModel: fact ? fact.enumValues.length === 0 : true // true: Fact values are indices, false: Fact values are FactMetadata.enumValues

    model: fact ? fact.rawEnumStrings : null
    displayLabels: {
        // Some pages supply their own model (e.g. structure scan direction).
        if (!fact || !model || model.length !== fact.rawEnumStrings.length)
            return []
        const raw = fact.rawEnumStrings
        for (let i = 0; i < raw.length; ++i) {
            if (model[i] !== raw[i])
                return []
        }
        return fact.enumStrings
    }

    function _factIndex() {
        return fact ? (indexModel ? fact.value : fact.enumIndex) : 0
    }

    currentIndex: _factIndex()

    onModelChanged: {
        // When the model changes, the index gets reset to 0, so make sure to
        // restore it correctly.
        // Since enumIndex could trigger a model change, we use callLater() to
        // avoid an event binding loop (the 2. call will for certain not trigger
        // another model change)
        Qt.callLater(function() {
            // A plain assignment drops the binding and hides later Fact refreshes.
            currentIndex = Qt.binding(_factIndex)
        })
    }

    onActivated: (index) => {
        if (indexModel) {
            fact.value = index
        } else {
            fact.value = fact.enumValues[index]
        }
    }
}
