// Standalone Qt Quick fixture for check_fact_controls.py. No vehicle or link.
#include "QGCApplication.h"
#include "Fact.h"
#include "fact_unitless.h"
#include <QGuiApplication>
#include <QQmlContext>
#include <QQmlExpression>
#include <QTimer>
#include <cassert>

int main(int argc, char **argv)
{
    QGuiApplication application(argc, argv);
    App app;
    testApp = &app;
    qmlRegisterType<Fact>("Fixture", 1, 0, "Fact");
    Fact choice(1, "TEST_CHOICE", FactMetaData::valueTypeInt32);
    Fact mask(1, "TEST_MASK", FactMetaData::valueTypeInt32);
    Fact unknown(1, "TEST_UNKNOWN", FactMetaData::valueTypeInt32);
    Fact frameClass(1, "FRAME_CLASS", FactMetaData::valueTypeInt32);
    Fact frameType(1, "FRAME_TYPE", FactMetaData::valueTypeInt32);
    frameClass.setEnumInfo({"Quad", "Hexa"}, {1, 2});
    frameType.setEnumInfo({"Plus", "X", "V", "H"}, {0, 1, 2, 3});
    frameClass.containerSetRawValue(1);
    frameType.containerSetRawValue(0);
    int writes = 0;
    for (Fact *fact : {&choice, &mask, &unknown, &frameClass, &frameType}) {
        fact->setFirmwareParameter(true);
        fact->metaData()->setRawDefaultValue(0);
        QObject::connect(fact, &Fact::containerRawValueChanged, [&writes]() { ++writes; });
    }
    QStringList labels{"Stabilize", "PosHold", "Custom"};
    QVariantList values{0, 16, 42};
    for (int i = 0; i < 32; ++i) {
        labels << QString("Test%1").arg(i);
        values << 100 + i;
    }
    choice.setEnumInfo(labels, values);
    choice.containerSetRawValue(16);
    mask.metaData()->setBitmaskInfo({"Barometer", "Compass", "Custom"}, {2, 4, 128});
    mask.containerSetRawValue(2 | 128 | 512);
    unknown.setEnumInfo(labels, values);
    unknown.containerSetRawValue(98);
    auto *ctx = app.engine.rootContext();
    ctx->setContextProperty("frameClassFact", &frameClass);
    ctx->setContextProperty("frameTypeFact", &frameType);
    ctx->setContextProperty("unknownChoice", &unknown);
    ctx->setContextProperty("choice", &choice);
    ctx->setContextProperty("mask", &mask);
    app.engine.load(QUrl::fromLocalFile(argv[1]));
    assert(!app.engine.rootObjects().isEmpty());
    auto *window = app.engine.rootObjects().first();
    auto check = [&](const QString &script, int expectedWrites = 0) {
        QQmlExpression expression(qmlContext(window), window, script);
        const QVariant result = expression.evaluate();
        if (expression.hasError() || !result.toBool())
            qFatal("%s failed: %s", qPrintable(script), qPrintable(expression.error().toString()));
        QEventLoop events;
        QTimer::singleShot(25, &events, &QEventLoop::quit);
        events.exec();
        assert(writes == expectedWrites);
    };
    // Filtered type order differs from the Fact. Neither a mismatched name
    // at a known value nor a known name at an unknown value may be translated.
    for (bool enhanced : {true, false, true}) {
        app.enhanced = enhanced;
        app.engine.retranslate();
        check(enhanced ? "mainColumn.titleText === '四旋翼 (Quad)' && combo.contentItem.text === '十字形 (Plus)'"
                       : "mainColumn.titleText === 'Quad' && combo.contentItem.text === 'Plus'");
        check("combo.currentIndex === 1 && combo.currentText === 'Plus' && combo.textAt(0) === 'X'");
        check("combo.displayLabels[2] === 'Vendor' && combo.displayLabels[3] === 'H'");
        assert(frameClass.rawValue() == 1 && frameType.rawValue() == 0);
    }
    frameType.containerSetRawValue(1);
    check("combo.currentIndex === 0 && combo.contentItem.text === 'X 形 (X)'");
    check("mainColumn._frameType = null; !combo.visible && combo.displayLabels[0] === 'X'");
    assert(frameType.rawValue() == 1 && writes == 0);
    app.enhanced = false;
    app.engine.retranslate();
    check("true");
    check("direct.currentIndex === 1");
    choice.containerSetRawValue(42);
    check("direct.currentIndex === 2");
    choice.containerSetRawValue(99);
    check("true");
    check("direct.currentIndex === 35 && direct.currentText.includes('99')");
    choice.containerSetRawValue(16);
    check("direct.currentIndex === 1");
    for (bool enhanced : {true, false, true, false}) {
        app.enhanced = !enhanced;
        app.engine.retranslate();
        check("edit(choice)");
        check("dialog.combo.currentIndex === 1 && dialog.combo.textAt(1) === 'PosHold'");
        check("dialog.combo.popup.open(); true");
        check("dialog.combo.popup.contentItem.positionViewAtEnd(); true");
        check("dialog.combo.popup.contentItem.contentY > 0");
        check("dialog.combo.popup.close(); dialog.combo.currentIndex = 2; dialog.combo.activated(2); true");
        app.enhanced = enhanced;
        app.engine.retranslate();
        choice.containerSetRawValue(16);
        check("dialog.combo.currentIndex === 2 && dialog.combo.textAt(2) === 'Custom'");
        check(enhanced ? "dialog.combo.contentItem.text === '自定义 (Custom)'"
                       : "dialog.combo.contentItem.text === 'Custom'");
        check(enhanced ? "direct.contentItem.text === '定点 (PosHold)'"
                       : "direct.contentItem.text === 'PosHold'");
        check("cancel()");
        assert(choice.rawValue() == 16);

        check("edit(mask)");
        check("dialog.bitmaskValue() === 130 && dialog.bits.count === 3");
        check("dialog.bits.itemAt(1).click(); true");
        check("dialog.bitmaskValue() === 134");
        app.enhanced = !enhanced;
        app.engine.retranslate();
        mask.containerSetRawValue(2 | 128 | 512);
        check("dialog.bitmaskValue() === 134");
        check(enhanced ? "dialog.bits.itemAt(0).text === 'Barometer'"
                       : "dialog.bits.itemAt(0).text === '气压计 (Barometer)'");
        check("cancel()");
        assert(mask.rawValue() == (2 | 128 | 512));
    }
    check("edit(unknownChoice)");
    check("dialog.combo.currentText.includes('98')");
    check("cancel()");
    assert(unknown.rawValue() == 98 && writes == 0);
    check("edit(mask)");
    mask.containerSetRawValue(4 | 512);
    check("dialog.bitmaskValue() === 4");
    check("cancel()");
    assert(mask.rawValue() == (4 | 512) && writes == 0);
    // The highlighted row must fill the popup even when it expands past the editor.
    app.enhanced = true;
    app.engine.retranslate();
    labels[1] = QStringLiteral("Analog Voltage and Current");
    choice.setEnumInfo(labels, values);
    check("width = 360; edit(choice)");
    check("dialog.combo.currentText === 'Analog Voltage and Current'");
    check("dialog.combo.contentItem.text === '模拟电压和电流 (Analog Voltage and Current)'");
    check("dialog.combo.popup.open(); true");
    check("Math.abs(dialog.combo.popup.contentItem.currentItem.width - dialog.combo.popup.availableWidth) <= 1");
    check("dialog.combo.popup.close(); cancel()");
    check("width = 944; true");
    // A long enum needs the full editor width when the reset button would squeeze it.
    labels[1] = QStringLiteral("Long option label ").repeated(18);
    choice.setEnumInfo(labels, values);
    choice.containerSetRawValue(16);
    check("metrics = Object.assign({}, metrics, {defaultFontPixelWidth: 16, defaultFontPointSize: 20}); true");
    check("edit(choice)");
    check("dialog.combo.width >= width * 0.75 - 1 && dialog.combo.currentIndex === 1");
    check("dialog.combo.popup.open(); true");
    check("dialog.combo.popup.contentItem.currentItem.height <= dialog.combo.popup.height");
    check("dialog.combo.popup.close(); cancel()");
    assert(choice.rawValue() == 16 && writes == 0);
    // Refreshing an open dialog must track the raw value, even when the model
    // is reordered. Only accepting an explicit selection may write a new code.
    check("edit(choice)");
    choice.containerSetRawValue(42);
    check("dialog.combo.currentIndex === 2 && dialog.combo.currentText === 'Custom'");
    choice.setEnumInfo({"Custom", "Stabilize", "PosHold"}, {42, 0, 16});
    check("true");
    check("dialog.combo.currentIndex === 0 && dialog.combo.currentText === 'Custom'");
    check("dialog.combo.currentIndex = 2; dialog.combo.activated(2); true");
    assert(choice.rawValue() == 42 && writes == 0);
    check("dialog.accept(); dialog.destroy(); true", 1);
    assert(choice.rawValue() == 16 && writes == 1);
    qInfo() << "Fact control checks passed";
}
