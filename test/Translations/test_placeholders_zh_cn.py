"""Guard dynamic Qt arguments in the standard and enhanced Chinese catalogs."""

from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET


TRANSLATIONS = Path(__file__).resolve().parents[2] / "translations"
ARGUMENT = re.compile(r"%L?(?:[1-9][0-9]?|n)")


class ChinesePlaceholders(unittest.TestCase):
    def test_translated_arguments(self):
        for kind in ("source", "json"):
            for edition in ("", "enhanced_"):
                path = TRANSLATIONS / f"qgc_{kind}_{edition}zh_CN.ts"
                for context in ET.parse(path).findall("context"):
                    name = context.findtext("name")
                    for message in context.findall("message"):
                        translation = message.find("translation")
                        if translation is None or translation.get("type") in (
                            "unfinished", "obsolete", "vanished"
                        ):
                            continue
                        source = message.findtext("source", "")
                        expected = sorted(ARGUMENT.findall(source))
                        for form in translation.findall("numerusform") or [translation]:
                            actual = sorted(ARGUMENT.findall(form.text or ""))
                            if expected or actual:
                                with self.subTest(catalog=path.name, context=name, source=source):
                                    self.assertEqual(expected, actual)


if __name__ == "__main__":
    unittest.main()
