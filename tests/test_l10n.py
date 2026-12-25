"""The app's Chinese dictionary (l10n/ and tools/l10n): the catalogs are well formed, the rules do what
l10n/patterns_test.tsv says, the copy the app reads (app/src/main/assets/l10n) matches the source, and the
screens' text goes through dev.peanuts.app.Tr."""

import io
import re
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.l10n import dict as catalog_dict, sync as l10n_sync  # noqa: E402

APP = ROOT / 'app' / 'src' / 'main' / 'java' / 'dev' / 'peanuts'


def source(path):
    return (APP / path).read_text(encoding='utf-8')


class Catalog(unittest.TestCase):
    def test_catalog_reads(self):
        catalog = catalog_dict.read_catalog(l10n_sync.EXACT, l10n_sync.PATTERNS)
        self.assertGreater(len(catalog.exact), 100, 'the dictionary holds the app text')
        for source_text, target in catalog.exact.items():
            self.assertTrue(target, source_text)
            self.assertEqual(catalog.show(source_text), target)

    def test_rules_and_assets(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = l10n_sync.sync(check=True)
        self.assertEqual(rc, 0, err.getvalue())

    def test_catalog_is_the_source_of_the_assets(self):
        for name in l10n_sync.COPIED:
            self.assertEqual((l10n_sync.L10N / name).read_bytes(), (l10n_sync.ASSETS / name).read_bytes(), name)

    def test_translated_text_is_not_translated_twice(self):
        catalog = catalog_dict.read_catalog(l10n_sync.EXACT, l10n_sync.PATTERNS)
        for source_text, target in catalog.exact.items():
            self.assertIsNone(catalog.translate(target), source_text)
            self.assertEqual(catalog.show(target), target)


class Imports(unittest.TestCase):
    """No phone compiles this repository's Java here: these keep the Tr views resolvable, which is what a build failed on."""

    NAMES = ('Tr', 'TrTextView', 'TrButton', 'TrCheckBox', 'TrSwitch', 'TrRadioButton')

    def test_every_file_that_names_a_tr_class_imports_it(self):
        for path in sorted((ROOT / 'app' / 'src' / 'main' / 'java').rglob('*.java')):
            text = path.read_text(encoding='utf-8')
            package = re.search(r'^package ([\w.]+);', text, re.M).group(1)
            for name in self.NAMES:
                if not re.search(r'\b%s\b' % name, text):
                    continue
                if package == 'dev.peanuts.app':
                    continue
                self.assertIn('import dev.peanuts.app.%s;' % name, text, '%s names %s' % (path, name))

    def test_the_tr_classes_are_named_without_their_package(self):
        # AdvancedPage holds a static field named dev, so a qualified dev.peanuts.app.Tr there named the boolean.
        for path in sorted((ROOT / 'app' / 'src' / 'main' / 'java').rglob('*.java')):
            lines = [l for l in path.read_text(encoding='utf-8').splitlines() if not l.startswith('import ')]
            for line in lines:
                self.assertNotIn('dev.peanuts.app.Tr', line, '%s: %s' % (path, line.strip()))


class Rules(unittest.TestCase):
    """The rules l10n/zh_CN.patterns.tsv holds: text the screens build with a part that changes."""

    def test_rules_are_tested(self):
        rows = [r for r in catalog_dict.read_tests(l10n_sync.TESTS)]
        self.assertGreater(len(rows), 10, 'every rule has a sample in l10n/patterns_test.tsv')
        catalog = catalog_dict.read_catalog(l10n_sync.EXACT, l10n_sync.PATTERNS)
        for _, source, expected in rows:
            self.assertEqual(catalog.show(source), expected, source)

    def test_a_dollar_in_a_replacement(self):
        rule = catalog_dict.Rule('Cost: (.+)', '费用：$$$1', re.compile('Cost: (.+)'))
        self.assertEqual(rule.apply('Cost: 5', None), '费用：$5')


class AndroidResources(unittest.TestCase):
    """The strings the app carries in res/values: Android picks values-zh-rCN when the phone's language is Chinese."""

    def test_every_resource_has_its_chinese(self):
        values = ROOT / 'app' / 'src' / 'main' / 'res' / 'values' / 'strings.xml'
        chinese = ROOT / 'app' / 'src' / 'main' / 'res' / 'values-zh-rCN' / 'strings.xml'
        en = resource_keys(values.read_text(encoding='utf-8'))
        zh = resource_keys(chinese.read_text(encoding='utf-8'))
        self.assertEqual(sorted(en), sorted(zh))
        for key, text in chinese_strings(chinese.read_text(encoding='utf-8')).items():
            self.assertTrue(any('\u4e00' <= c <= '\u9fff' for c in text), key)


def resource_keys(xml):
    return set(re.findall(r'<string name="([\w_]+)"', xml))


def chinese_strings(xml):
    return dict(re.findall(r'<string name="([\w_]+)">(.*?)</string>', xml, re.S))


class Wiring(unittest.TestCase):
    """Tr reads the dictionary first thing in every process, and the screens' text reaches it."""

    def test_dictionary_is_loaded_at_start(self):
        self.assertIn('Tr.init(this)', source('app/NxApp.java'))

    def test_dialogs_go_through_tr(self):
        sheet = source('ui/Sheet.java')
        for call in ('Tr.t(t)', 'Tr.t(m)', 'Tr.t(b.getText())', 'translated(items)'):
            self.assertIn(call, sheet, call)

    def test_notes_go_through_tr(self):
        self.assertIn('Tr.t(text)', source('ui/Toasts.java'))

    def test_labels_are_the_tr_views(self):
        self.assertIn('extends TextView', source('app/TrTextView.java'))
        for widget in ('Button', 'CheckBox', 'Switch', 'RadioButton'):
            self.assertIn('extends %s' % widget, source('app/Tr%s.java' % widget))
        # An EditText keeps what the player typed or named: its setText is not a label the screen set, and EditText.getText()
        # answers an Editable, so there is no TrEditText.
        self.assertFalse((APP / 'app/TrEditText.java').exists())
        self.assertNotIn('TrEditText', '\n'.join(p.read_text(encoding='utf-8') for p in APP.rglob('*.java')))

    def test_views_keep_the_english_they_were_given(self):
        # The screens find a row, its icon and its section by the label's text (SettingsPage.title,
        # SettingsSections.place): getText must answer the English that was set, not the Chinese shown.
        tr = source('app/TrTextView.java')
        self.assertIn('contentEquals(shown) ? given : cur', tr)
        self.assertIn('instanceof Editable', tr)

    def test_language_follows_the_phone(self):
        tr = source('app/Tr.java')
        self.assertIn('Locale.getDefault().getLanguage()', tr)
        self.assertIn('l10n/zh_CN.tsv', tr)
        self.assertIn('l10n/zh_CN.patterns.tsv', tr)


if __name__ == '__main__':
    unittest.main()
