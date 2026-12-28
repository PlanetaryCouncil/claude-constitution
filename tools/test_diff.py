"""Run with python3 tools/test_diff.py. Only the standard library is needed."""
import html
import re
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfile

sys.path.insert(0, str(Path(__file__).parent))
from number_constitution import number

ROOT = Path(__file__).resolve().parents[1]
REV = "6ac324c75ae4c1e52c222b0a4c7ad10a2269a6f6"


def clean(text):
    text = re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s*(?:\* |\d+\. )", "", text)
    return " ".join(text.replace("*", "").replace("'", "’").split())


class DiffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (ROOT / "index.html").read_text(encoding="utf-8")
        cls.rows = cls.page.split('<div class="row')[1:]
        cls.filtered = "".join(r for r in cls.rows if re.search(r' (told|context)\b', r.split('">')[0]))

    def row(self, anchor):
        rows = [r for r in self.rows if f'id="{anchor}"' in r]
        self.assertEqual(len(rows), 1, anchor)
        return rows[0]

    def test_all_source_text_and_links(self):
        for prefix, date, start, count in [('a', '20260120', 85, 411), ('b', '20261221', 65, 249)]:
            name = date + "-constitution.md"
            lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
            expected = {i: clean(s) for i, s in enumerate(lines, 1)
                        if i >= start and s.strip() and not s.startswith('#')}
            actual = {}
            for n, url, label, body in re.findall(
                    rf'<a class="ln" id="{prefix}(\d+)" href="([^"]+)"[^>]*? data-alt="(\d+)">[^<]*</a>(.*?)</p>', self.page):
                self.assertEqual(url, f"https://github.com/anthropics/claude-constitution/blob/{REV}/{name}?plain=1#L{n}")
                self.assertEqual(n, label)
                self.assertNotIn(int(n), actual)
                actual[int(n)] = html.unescape(re.sub('<[^>]+>', '', body))
            self.assertEqual(len(actual), count)
            self.assertEqual(actual, expected)
            if prefix == 'b':
                self.assertEqual(list(actual), list(expected))

    def test_navigation(self):
        ids = re.findall(r' id="([^"]+)"', self.page)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertFalse(set(re.findall(r'href="#([^"]+)"', self.page)) - set(ids))

    def test_context(self):
        self.assertEqual(self.page.count('<h3 id="c'), 18)
        self.assertEqual(self.page.count('class="evidence"'), 43)
        # The filter shows the changes Anthropic names, and only those.
        self.assertEqual(self.filtered.count('<h3 id="c'), 11)
        self.assertNotIn('<i>', self.filtered)
        self.assertNotIn('id="b362"', self.filtered)
        for n in [301, 360, 363, 370, 372, 373, 374]:
            self.assertIn(f'id="b{n}"', self.filtered)
        for old, new in enumerate([366, 367, 365, 364, 362, 363, 368], 513):
            self.assertIn(f'id="a{old}"', self.row(f'b{new}'))
        self.assertIn('Same words', self.row('a519'))
        self.assertIn('<mark>.</mark>', self.row('a519'))

    def test_splits_and_no_forced_match(self):
        self.assertIn('id="b479"', self.row('a782'))
        self.assertIn('href="#b477"', self.row('a782'))
        self.assertIn('href="#a782"', self.row('b477'))
        self.assertIn('id="b457"', self.row('a774'))
        self.assertIn('id="b155"', self.row('a265'))
        self.assertIn('class="old none"', self.row('b493'))
        self.assertIn('class="new none"', self.row('a481'))
        self.assertIn('id="b220"', self.row('a414'))
        self.assertNotIn('<mark>', self.row('b181'))
        self.assertIn('Reframed', self.row('b181'))

    def test_columns_line_up(self):
        # Each filled column starts with an optional heading, one label and one passage.
        cells = re.findall(r'<div class="(?:old|new)">(.*?)(?=<div class="(?:new|row|sec|rest)|</main>)', self.page, re.S)
        self.assertGreater(len(cells), 400)
        for c in cells:
            self.assertRegex(c, r'^(<h4>.*?</h4>)?<div class="status"')
            self.assertEqual(c.count('class="status"'), 1)
            self.assertEqual(c.count('class="ln"'), 1)
        row = self.row('b69')
        self.assertLess(row.index('id="a617"'), row.index('id="a89"'))

    def test_citations(self):
        for old, date in [(True, '20260120'), (False, '20261221')]:
            source = (ROOT / f'{date}-constitution.md').read_text(encoding='utf-8')
            text, cites, _ = number(source)
            # The numbered copies in pull request #17 are the authority.
            self.assertEqual(text, (ROOT / f'{date}-constitution-numbered.md').read_text(encoding='utf-8'))
            side = 'a' if old else 'b'
            shown = dict(re.findall(rf'<a class="ln" id="{side}(\d+)"[^>]*>([^<]*)</a>', self.page))
            self.assertEqual({int(k): v for k, v in shown.items()}, cites)
            for n, text in re.findall(rf'<a class="away" href="#{side}(\d+)"[^>]*>([^<]*)</a>', self.page):
                self.assertEqual(text.split(' ')[-1], cites[int(n)])
        for anchor, line in [('dec-74-A', 'b362'), ('jan-122-E', 'a517'), ('dec-41-A-1', 'b192')]:
            self.assertRegex(self.page, rf'<p id="{anchor}"[^>]*><a class="ln" id="{line}"')
        self.assertNotRegex(self.page, r'class="(?:remark|note)">[^<]*(?:January|December|Compare|at|and|alongside) \d\d')

    def test_semantic_links(self):
        labels = dict(re.findall(r'class="status" id="t([ab]\d+)"(.*?)</div>', self.page))
        self.assertEqual(len(labels), 660)
        for src, label in labels.items():
            self.assertRegex(label, r'<strong>[^<]+</strong>')
            for dest in re.findall(r'href="#([ab]\d+)"', label):
                self.assertNotEqual(src[0],dest[0])
                self.assertIn(f'href="#{src}"', labels[dest])
        for line in (ROOT / 'tools/january.tsv').read_text(encoding='utf8').splitlines():
            n,theme,dests,kind,_ = line.split('\t')
            label = labels['a'+n]
            self.assertIn(f'data-kind="{kind}"', label)
            self.assertIn(html.escape(theme), label)
            if dests != '-':
                self.assertIn(f'id="b{dests.split(",")[0]}"', self.row('a'+n))
                for dest in dests.split(','):
                    self.assertIn(f'href="#b{dest}"',label)

    def test_reproducible_and_fail_closed(self):
        with TemporaryDirectory() as d:
            tmp = Path(d)
            (tmp / 'tools').mkdir()
            for path in [*ROOT.glob('2026????-constitution.md'),
                         *(ROOT / 'tools' / f for f in ('build_diff.py', 'sentences.py',
                                                        'number_constitution.py', 'diff_template.html', 'specimen-007.jpg', 'january.tsv', 'december.tsv'))]:
                copyfile(path, tmp / path.relative_to(ROOT))
            cmd = [sys.executable, 'tools/build_diff.py']
            subprocess.run(cmd, cwd=tmp, check=True, stdout=subprocess.DEVNULL)
            self.assertEqual((tmp / "index.html").read_text(encoding="utf-8"), self.page)
            with (tmp / '20261221-constitution.md').open('a') as f:
                f.write('changed')
            result = subprocess.run(cmd, cwd=tmp, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'Recheck source links', result.stderr)


if __name__ == "__main__":
    unittest.main()
