/****************************************************************************
 *
 * (c) 2021 QGROUNDCONTROL PROJECT <http://www.qgroundcontrol.org>
 *
 * QGroundControl is licensed according to the terms in the file
 * COPYING.md in the root of the source code directory.
 *
 ****************************************************************************/


#include "ComponentInformationTranslationTest.h"
#include "ComponentInformationTranslation.h"
#include "CompInfoParam.h"
#ifndef QGC_DISABLE_PX4_PLUGIN
#include "PX4ParameterMetaData.h"
#endif
#include "QGCCachedFileDownload.h"

#include <QtCore/QTemporaryFile>
#include <QtTest/QTest>

void ComponentInformationTranslationTest::_basic_test()
{
    QString translationJson = ":/unittest/TranslationTest.json";
    QString translationTs = ":/unittest/TranslationTest_de_DE.ts";
    ComponentInformationTranslation* translation = new ComponentInformationTranslation(this, new QGCCachedFileDownload("", this));
    QString tempFilename = translation->translateJsonUsingTS(translationJson, translationTs);

    QVERIFY(!tempFilename.isEmpty());

    // Compare json files
    QFile translationJsonFile(translationJson);
    QVERIFY(translationJsonFile.open(QFile::ReadOnly | QFile::Text));
    QByteArray expectedOutput = translationJsonFile.readAll().replace("translate-me", "TRANSLATED");

    QJsonDocument expectedJson;
    readJson(expectedOutput, expectedJson);

    QFile tempJson(tempFilename);
    QVERIFY(tempJson.open(QFile::ReadOnly | QFile::Text));
    QByteArray translatedOutput = tempJson.readAll();
    QJsonDocument translatedJson;
    readJson(translatedOutput, translatedJson);

    QVERIFY(expectedJson == translatedJson);
}

void ComponentInformationTranslationTest::readJson(const QByteArray& bytes, QJsonDocument& jsonDoc)
{
    QJsonParseError parseError;
    jsonDoc = QJsonDocument::fromJson(bytes, &parseError);
    QTEST_ASSERT(parseError.error == QJsonParseError::NoError);
    QVERIFY(!jsonDoc.isEmpty());
}

void ComponentInformationTranslationTest::_indexedParameterMetadata()
{
    QTemporaryFile file;
    QVERIFY(file.open());
    const QByteArray json = R"({"version":1,"parameters":[
        {"name":"EXAMPLE_{n}","type":"Int32","shortDesc":"Short {n}","longDesc":"Details for index {n}"},
        {"name":"BANK{n}_GAIN","type":"Float","shortDesc":"Gain {n}"}
    ]})";
    QCOMPARE(file.write(json), json.size());
    file.close();

    CompInfoParam component(MAV_COMP_ID_AUTOPILOT1, nullptr);
    QVERIFY(!component.hasMatchingParameterTranslations());
    component.setJson(file.fileName());
    QVERIFY(component.hasMatchingParameterTranslations());
    const auto *indexed = component.factMetaDataForName("EXAMPLE_17", FactMetaData::valueTypeInt32);
    QCOMPARE(indexed->name(), QStringLiteral("EXAMPLE_17"));
    QCOMPARE(indexed->shortDescription(), QStringLiteral("Short 17"));
    QCOMPARE(indexed->longDescription(), QStringLiteral("Details for index 17"));
    const auto *gain = component.factMetaDataForName("BANK2_GAIN", FactMetaData::valueTypeFloat);
    QCOMPARE(gain->shortDescription(), QStringLiteral("Gain 2"));
    QVERIFY(gain->longDescription().isEmpty());

    // A nearby identifier must not inherit another parameter's descriptions or constraints.
    for (const QString &other : {QStringLiteral("EXAMPLE_17_EXT"), QStringLiteral("OTHER_EXAMPLE_17")}) {
        const auto *unknown = component.factMetaDataForName(other, FactMetaData::valueTypeFloat);
        QVERIFY(unknown->shortDescription().isEmpty());
        QVERIFY(unknown->longDescription().isEmpty());
        QCOMPARE(unknown->type(), FactMetaData::valueTypeFloat);
    }

    QTemporaryFile newer;
    QVERIFY(newer.open());
    QVERIFY(newer.write(R"({"version":2,"parameters":[]})") > 0);
    newer.close();
    CompInfoParam unsupported(MAV_COMP_ID_AUTOPILOT1, nullptr);
    unsupported.setJson(newer.fileName());
    QVERIFY(!unsupported.hasMatchingParameterTranslations());
}

void ComponentInformationTranslationTest::_firstPX4Parameter()
{
#ifdef QGC_DISABLE_PX4_PLUGIN
    QSKIP("PX4 parameter metadata is not built");
#else
    QTemporaryFile file;
    QVERIFY(file.open());
    const QByteArray xml = R"(<parameters>
        <version>3</version>
        <group name="Examples">
          <parameter name="FIRST" type="INT32" default="23">
            <short_desc>First field</short_desc><long_desc>First details</long_desc>
            <unit>Hz</unit><min>10</min><max>75</max>
          </parameter>
          <parameter name="NEXT" type="INT32"><short_desc>Next field</short_desc></parameter>
        </group>
    </parameters>)";
    QCOMPARE(file.write(xml), xml.size());
    file.close();

    PX4ParameterMetaData reader;
    reader.loadParameterFactMetaDataFile(file.fileName());
    const auto *first = reader.getMetaDataForFact("FIRST", MAV_TYPE_GENERIC, FactMetaData::valueTypeInt32);
    QCOMPARE(first->shortDescription(), QStringLiteral("First field"));
    QCOMPARE(first->longDescription(), QStringLiteral("First details"));
    QCOMPARE(first->rawUnits(), QStringLiteral("Hz"));
    QCOMPARE(first->rawMin().toInt(), 10);
    QCOMPARE(first->rawMax().toInt(), 75);
    QCOMPARE(first->rawDefaultValue().toInt(), 23);
    const auto *next = reader.getMetaDataForFact("NEXT", MAV_TYPE_GENERIC, FactMetaData::valueTypeInt32);
    QCOMPARE(next->shortDescription(), QStringLiteral("Next field"));
    QVERIFY(next->longDescription().isEmpty());
#endif
}
