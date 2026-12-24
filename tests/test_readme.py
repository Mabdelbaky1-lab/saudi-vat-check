"""Tests for README.md: its counts are right, its examples really run, and its links lead somewhere."""

import json
import re
import shlex
import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import engine  # noqa: E402
from find_rule import evidence, load_numbers  # noqa: E402
from saudi_vat import WORDS, check, message  # noqa: E402

README = (ROOT / "README.md").read_text(encoding="utf-8")
ENGLISH, ARABIC = README.split("\n## العربية\n")


def examples(language):
    """Return (example, output) for every example in this language.

    The output is the text block right after the example, or "" if there is none.
    """
    return re.findall(r"^```%s\n(.*?)^```\n(?:\n```text\n(.*?)^```\n)?" % language, README, re.M | re.S)


class Facts(unittest.TestCase):
    def test_the_counts(self):
        numbers, misfits = load_numbers(DATA / "numbers.csv"), load_numbers(DATA / "misfits.csv")
        e = evidence(numbers)
        e.update(all=len(numbers) + len(misfits), misfits=len(misfits), others=len(numbers) - e["first_rows_needed"])
        self.assertEqual(e["zeros_seen"], 0)
        english = " ".join(ENGLISH.split())
        for words in ("fits {collected:,} of the {all:,} VAT numbers on our list", "The other {misfits:,} are",
                      "first {first_rows_needed:,} numbers", "{predicted_by_first_rows:,} of the other {others:,}",
                      "{predicted_when_left_out:,} of {collected:,}", "{typos_noticed:,} of {typos_tried:,} mistakes",
                      "{swaps_noticed:,} of {swaps_tried:,} swaps", "None of our {collected:,} numbers",
                      "about {zeros_expected:.0f}"):
            self.assertIn(words.format(**e), english)
        for key in ("all", "collected", "first_rows_needed", "predicted_by_first_rows", "typos_noticed"):
            self.assertIn("{:,}".format(e[key]), ARABIC, key)

    def test_the_numbers_it_mentions(self):
        mentioned = set(re.findall(r"\b[0-9]{10}(?:[0-9]{5})?\b", README))
        self.assertGreater(len(mentioned), 9)
        # The rule only needs the first ten digits, so it works for the ten-digit tax numbers too.
        look_again = {n for n in mentioned if check(n[:10] + "00003").answer != "fits"}
        self.assertEqual(look_again, {"310000699600003", "3001534796", "3101032957"} |
                         set(load_numbers(DATA / "misfits.csv")))
        real = {n[:10] for n in load_numbers(DATA / "numbers.csv")}
        self.assertLessEqual({n[:10] for n in mentioned - look_again}, real)

    def test_the_answers_it_quotes(self):
        result = check("310000699600003")
        for part, lang in ((ENGLISH, "en"), (ARABIC, "ar")):
            self.assertIn("\n> **%s.** %s\n" % (WORDS["answers"][result.answer][lang], message(result, lang)), part)


class Examples(unittest.TestCase):
    def test_every_block_is_tested(self):
        fences = re.findall(r"^ *```(.*)$", README, re.M)
        languages = [language for language in fences if language]
        self.assertEqual(len(fences), 2 * len(languages))
        self.assertEqual(set(languages), {"python", "shell", "javascript", "sql", "text"})
        shown = [output for language in ("python", "shell", "javascript") for _, output in examples(language) if output]
        self.assertEqual(len(shown), languages.count("text"))

    def test_python(self):
        for code, shown in examples("python"):
            self.assertEqual(self.run_python("-c", code), shown)

    def test_shell(self):
        in_a_sentence = re.findall(r"`(python3 saudi_vat\.py [^`\n]*)`", README)
        self.assertGreater(len(in_a_sentence), 0)
        for command, shown in examples("shell") + [(command, "") for command in in_a_sentence]:
            program, *arguments = shlex.split(command)
            self.assertEqual(program, "python3")
            printed = self.run_python(*arguments)
            self.assertNotEqual(printed, "")
            if shown:
                self.assertEqual(printed, shown)

    def run_python(self, *arguments):
        done = subprocess.run([sys.executable, *arguments], cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(done.stderr.decode("utf-8", "replace"), "")
        return done.stdout.decode("utf-8").replace("\r\n", "\n")

    def test_javascript(self):
        script = (ROOT / "saudi_vat.js").read_text(encoding="utf-8")
        for code, shown in examples("javascript"):
            printed = engine.run(
                "var module = { exports: {} };\n%s\nfunction example(require, console) {\n%s\n}" % (script, code),
                """(function () {
                    var printed = [];
                    example(function (name) {
                        if (name !== "./saudi_vat.js") { throw new Error("There is no " + name); }
                        return module.exports;
                    }, { log: function (text) { printed.push(text + "\\n"); } });
                    return printed.join("");
                })()""")
            self.assertEqual(printed, shown)

    def test_sql(self):
        found = re.findall(r"^```sql\n(.*?)^```\n.*?\n((?:\|[^\n]*\n)+)", README, re.M | re.S)
        self.assertEqual(len(found), README.count("```sql"))
        for code, table in found:
            database = sqlite3.connect(":memory:")
            self.addCleanup(database.close)
            database.executescript(code)
            rows = database.execute((ROOT / "saudi_vat.sql").read_text(encoding="utf-8"))
            head, _, *body = [[cell.strip() for cell in line.split("|")[1:-1]] for line in table.splitlines()]
            self.assertEqual(head, [column[0] for column in rows.description])
            self.assertEqual(body, [["" if value is None else str(value) for value in row] for row in rows])


class Text(unittest.TestCase):
    def test_every_link_leads_somewhere(self):
        headings = re.findall(r"^#+ (.*)$", README, re.M)
        places = {"#" + re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-") for heading in headings}
        links = re.findall(r"\]\(([^)\s]*)\)", README)
        self.assertEqual(len(links), README.count("]("))
        for link in links:
            if link.startswith("#"):
                self.assertIn(link, places)
            elif not link.startswith("https://"):
                self.assertTrue((ROOT / link).is_file(), link)

    def test_words_to_avoid(self):
        for words in ("invalid", "guarantee", "first ever", "only tool"):
            self.assertNotIn(words, README.lower())

    def test_the_arabic_part(self):
        self.assertTrue(ENGLISH.endswith('\n<div dir="rtl">\n'))
        text, end = ARABIC.rstrip("\n").rsplit("\n", 1)
        self.assertEqual(end, "</div>")
        headings = re.findall(r"^#+ .*$", text, re.M)
        self.assertEqual(headings, ["### ما تفعله هذه الأداة", "### طريقة الاستخدام",
                                    "### مدى موثوقية طريقة الحساب", "### ما لا تكشفه هذه الأداة"])
        for heading in re.findall(r"^#+ .*$", README, re.M):
            self.assertNotIn("القاعدة", heading)
        # GitHub sets the direction of a paragraph, a heading or a list from its first letter.
        for line in filter(None, text.splitlines()):
            self.assertRegex(re.search(r"[^\W\d_]", line).group(), "[\u0621-\u064a]", line)


if __name__ == "__main__":
    unittest.main()
