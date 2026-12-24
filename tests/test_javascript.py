"""Tests for saudi_vat.js: it must give the same answers as saudi_vat.py."""

import csv
import io
import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import engine  # noqa: E402
from find_rule import load_numbers  # noqa: E402
from saudi_vat import check, message  # noqa: E402

SOURCE = (ROOT / "saudi_vat.js").read_text(encoding="utf-8")
CASES = json.loads((ROOT / "tests" / "cases.json").read_text(encoding="utf-8"))["cases"]
WORDS = json.loads((ROOT / "words.json").read_text(encoding="utf-8"))
FOUR_FIELDS = "function (r) { return [r.number, r.answer, r.reason, r.digits]; }"


def js(call):
    return engine.run(SOURCE, call)


def checked_in_javascript(texts):
    """Return the four fields that saudi_vat.js gives for each text."""
    return js("%s.map(function (text) { return saudiVat.check(text); }).map(%s)" % (json.dumps(texts), FOUR_FIELDS))


def random_texts():
    """Return 10,000 texts, always the same ones. About half are 15 digits that start and end with 3."""
    choose = random.Random(103)
    ordinary, arabic, persian = "0123456789", "٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹"
    spaces, dashes = " \t\v\u00a0\u1680\u2003\u202f\u3000", "-\u2010\u2013\u2014\u2212"
    invisible, letters = "\u00ad\u061c\u200b\u200f\u202b\u2066\ufeff", "SAOxeEé\u0633"
    texts = []
    for _ in range(5000):
        digits = "3" + "".join(choose.choice(ordinary) for _ in range(13)) + "3"
        digits = [choose.choice((arabic, persian))[int(d)] if choose.random() < 0.1 else d for d in digits]
        for _ in range(choose.randint(0, 3)):
            digits.insert(choose.randint(0, len(digits)), choose.choice(spaces + dashes + invisible))
        texts.append("".join(digits))
    for _ in range(4000):
        pieces = choose.choices((ordinary, arabic, persian, spaces, dashes, invisible, letters, ".,\u066b"),
                                (70, 5, 3, 6, 5, 5, 4, 2), k=choose.randint(0, 18))
        texts.append("".join(map(choose.choice, pieces)))
    for _ in range(1000):
        text = choose.choice(ordinary) + choose.choice(("", ".", ",", "\u066b"))
        text += "".join(choose.choice(ordinary) for _ in range(choose.randint(0, 6)))
        text += choose.choice(("E+", "e+", "E", "e", "E-", " E+")) + choose.choice(("14", "1", "", "\u0661\u0664"))
        texts.append(choose.choice(("", " ", "\u200e")) + text + choose.choice(("", " ", " x")))
    choose.shuffle(texts)
    return texts


class SameAsPython(unittest.TestCase):
    maxDiff = 2000

    def test_every_case(self):
        found = checked_in_javascript([case["text"] for case in CASES])
        self.assertEqual(len(found), len(CASES))
        for case, fields in zip(CASES, found):
            with self.subTest(case["why"]):
                self.assertEqual(fields, [case["number"], case["answer"], case["reason"], case["digits"]])

    def test_every_character(self):
        found = js("""(function () {
            var all = [];
            for (var code = 0; code < 65536; code += 1) {
                var r = saudiVat.check("300000" + String.fromCharCode(code) + "699600003");
                all.push([r.number, r.answer, r.reason, r.digits]);
            }
            return all;
        })()""")
        self.assertEqual(len(found), 0x10000)
        for code, fields in enumerate(found):
            self.assertEqual(fields, list(check("300000" + chr(code) + "699600003")), hex(code))

    def test_random_texts(self):
        texts = random_texts()
        self.assertEqual(len(texts), 10000)
        self.assertLessEqual(max(map(len, texts)), 18)
        results = [check(text) for text in texts]
        # The texts must reach every kind of answer, or this test would prove little.
        for reason in ("matches", "shortened", "not_digits", "length", "start_end", "check_digit", "tenth_is_zero"):
            self.assertGreater(sum(r.reason == reason for r in results), 15, reason)
        for text, result, fields in zip(texts, results, checked_in_javascript(texts)):
            self.assertEqual(fields, list(result), ascii(text))

    def test_messages_and_labels(self):
        texts = json.dumps([case["text"] for case in CASES])
        found = js("""%s.map(function (text) {
            var r = saudiVat.check(text);
            return [
                [saudiVat.message(r, "en"), saudiVat.message(r, "ar"), saudiVat.message(r)],
                [saudiVat.label(r.answer, "en"), saudiVat.label(r.answer, "ar"), saudiVat.label(r.answer)]
            ];
        })""" % texts)
        self.assertEqual(len(found), len(CASES))
        for case, (messages, labels) in zip(CASES, found):
            r = check(case["text"])
            word = WORDS["answers"][case["answer"]]
            self.assertEqual(messages, [message(r, "en"), message(r, "ar"), message(r)])
            self.assertEqual(labels, [word["en"], word["ar"], word["en"]])


class Contents(unittest.TestCase):
    def test_words_and_samples_match_the_files(self):
        self.assertEqual(js("saudiVat.WORDS"), WORDS)
        self.assertEqual(js("saudiVat.SAMPLES"), load_numbers(DATA / "samples.csv"))

    def test_collected_matches_the_files(self):
        fitting = len(load_numbers(DATA / "numbers.csv"))
        everything = fitting + len(load_numbers(DATA / "misfits.csv"))
        self.assertEqual(js("saudiVat.COLLECTED"), {"all": everything, "fitting": fitting})

    def test_types(self):
        found = js("""[null, 1.5, undefined, NaN, true, {}, ["3"]].map(function (value) {
            try { saudiVat.check(value); return "no error"; } catch (error) { return error instanceof TypeError; }
        })""")
        self.assertEqual(found, [True] * 7)
        self.assertEqual(js("saudiVat.check(300000699600003).answer"), "fits")

    def test_node_can_load_it(self):
        found = engine.run("var module = { exports: {} };\n" + SOURCE,
                           'module.exports.check("300000699600003").answer')
        self.assertEqual(found, "fits")

    def test_it_defines_only_one_name(self):
        found = engine.run("var before = Object.getOwnPropertyNames(this);\n" + SOURCE,
                           "Object.getOwnPropertyNames(this).filter(function (name) { return before.indexOf(name) < 0; })")
        self.assertIn(found, (["saudiVat"], []))  # [] in Node, where a file keeps its names to itself


class Lines(unittest.TestCase):
    def lines(self, text):
        return js("saudiVat.checkLines(%s)" % json.dumps(text))

    def test_a_pasted_column(self):
        found = self.lines("300000699600003 \r\n\r\n  SA1\n٣٠٠٠٠٠٦٩٩٦٠٠٠٠٣")
        self.assertEqual([(r["line"], r["typed"], r["answer"]) for r in found],
                         [(1, "300000699600003", "fits"), (3, "SA1", "look_again"), (4, "٣٠٠٠٠٠٦٩٩٦٠٠٠٠٣", "fits")])
        self.assertEqual(sorted(found[0]), ["answer", "digits", "line", "number", "reason", "typed"])

    def test_other_line_breaks(self):
        found = self.lines("300000699600003\u000b300002471110003\u2028300000699600003")
        self.assertEqual([r["answer"] for r in found], ["fits"] * 3)

    def test_typed_loses_only_the_spaces_at_the_ends(self):
        found = self.lines("\u00a0\ufeffVAT\t1\u3000")  # the built-in trim() would drop U+FEFF too
        self.assertEqual([r["typed"] for r in found], ["\ufeffVAT\t1"])

    def test_nothing(self):
        for text in ("", "\n\n", " \r\n\u200f\n-"):
            self.assertEqual(self.lines(text), [])

    def test_copied_text_survives_a_spreadsheet(self):
        text = json.dumps('300 000 699 600 003\n=1+1\tx\n"=1+1"')
        for lang in ("en", "ar"):
            with self.subTest(lang):
                copied = js('saudiVat.toText(saudiVat.checkLines(%s), "%s")' % (text, lang))
                rows = list(csv.reader(io.StringIO(copied, newline=""), dialect="excel-tab"))
                answers, reasons, page = WORDS["answers"], WORDS["reasons"], WORDS["page"]
                self.assertEqual(rows, [
                    [page[key][lang] for key in ("column_number", "column_answer", "column_reason")],
                    ["300000699600003", answers["fits"][lang], reasons["matches"][lang]],
                    ["'=1+1 x", answers["look_again"][lang], reasons["not_digits"][lang]],
                    ['"=1+1"', answers["look_again"][lang], reasons["not_digits"][lang]],
                ])
                self.assertFalse(copied.endswith("\n"))

    def test_first_column_of_the_copied_text(self):
        typed = ["SA 300000699600003", "3.00001E+14", "3000 0069 96", "3100-0069-9600-003", "x" * 60, '="1"', "+1x", "@x", "-x"]
        copied = js("saudiVat.toText(saudiVat.checkLines(%s))" % json.dumps("\n".join(typed)))
        rows = list(csv.reader(io.StringIO(copied, newline=""), dialect="excel-tab"))
        self.assertEqual([row[0] for row in rows], [
            "Number", "SA 300000699600003", "3.00001E+14", "3000 0069 96", "310000699600003", "x" * 60, "'=\"1\"", "'+1x", "'@x", "'-x"])


class Engine(unittest.TestCase):
    def test_it_leaves_no_file_behind(self):
        self.assertEqual(engine.run("var a = 1;  // a comment", "a + 1"), 2)
        with self.assertRaisesRegex(RuntimeError, "oops"):
            engine.run('throw new Error("oops");', "1")
        self.assertEqual(list((ROOT / "tests").glob("engine-*")), [])


if __name__ == "__main__":
    unittest.main()
