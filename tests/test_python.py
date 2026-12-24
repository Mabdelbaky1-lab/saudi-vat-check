"""Tests for saudi_vat.py: the functions, and the command."""

import csv
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT))

from find_rule import load_numbers  # noqa: E402
from saudi_vat import SAMPLES, WORDS, check, message  # noqa: E402

CASES = json.loads((ROOT / "tests" / "cases.json").read_text(encoding="utf-8"))["cases"]


class Functions(unittest.TestCase):
    def test_every_case(self):
        for case in CASES:
            with self.subTest(case["why"]):
                r = check(case["text"])
                self.assertEqual((r.number, r.answer, r.reason, r.digits),
                                 (case["number"], case["answer"], case["reason"], case["digits"]))

    def test_every_collected_number_fits(self):
        for n in load_numbers(DATA / "numbers.csv"):
            self.assertEqual(check(n).answer, "fits", n)

    def test_no_single_typo_in_the_first_ten_digits_fits(self):
        for n in load_numbers(DATA / "numbers.csv"):
            for i in range(10):
                for d in "0123456789":
                    if d != n[i]:
                        self.assertNotEqual(check(n[:i] + d + n[i + 1:]).answer, "fits")

    def test_no_swap_of_neighbours_in_the_first_ten_digits_fits(self):
        for n in load_numbers(DATA / "numbers.csv"):
            for i in range(9):
                if n[i] != n[i + 1]:
                    self.assertNotEqual(check(n[:i] + n[i + 1] + n[i] + n[i + 2:]).answer, "fits")

    def test_every_character(self):
        gone = {0xAD, 0x61C, *range(0x200B, 0x2010), *range(0x202A, 0x202F), *range(0x2060, 0x2065),
                *range(0x2066, 0x206A), 0xFEFF,                                              # invisible
                *range(0x09, 0x0E), 0x20, 0xA0, 0x1680, *range(0x2000, 0x200B), 0x2028, 0x2029,
                0x202F, 0x205F, 0x3000,                                                      # spaces
                0x2D, *range(0x2010, 0x2016), 0x2212}                                        # dashes
        digits = {*range(0x30, 0x3A), *range(0x660, 0x66A), *range(0x6F0, 0x6FA)}
        for code in range(0x10000):
            reason = "matches" if code in gone else "length" if code in digits else "not_digits"
            self.assertEqual(check("300000" + chr(code) + "699600003").reason, reason, hex(code))

    def test_types(self):
        self.assertEqual(check(300000699600003).answer, "fits")
        for wrong in (None, 300000699600003.0, [], b"300000699600003"):
            with self.assertRaises(TypeError):
                check(wrong)

    def test_words_and_samples_match_the_files(self):
        self.assertEqual(WORDS, json.loads((ROOT / "words.json").read_text(encoding="utf-8")))
        self.assertEqual(SAMPLES, frozenset(load_numbers(DATA / "samples.csv")))

    def test_message(self):
        self.assertEqual(message(check("30000069960000")), "Digits found: 14. A VAT number has 15.")
        self.assertEqual(message(check("30000069960000"), "ar"), "عدد الخانات: 14. الرقم الضريبي من 15 خانة.")


FITS = "300000699600003"
WRONG = "310000699600003"
ZERO = "300000050000003"


def words(reason, lang="en"):
    return WORDS["reasons"][reason][lang]


class Command(unittest.TestCase):
    env = {}

    def run_command(self, *args, typed="", code=0):
        """Run the command, check its exit code and return what it prints, as text."""
        done = subprocess.run([sys.executable, str(ROOT / "saudi_vat.py"), *args], input=typed.encode("utf-8"),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={**os.environ, **self.env})
        self.assertEqual(done.returncode, code, done.stderr.decode("utf-8", "replace"))
        self.errors = done.stderr.decode("utf-8", "replace")
        self.assertNotIn("Traceback", self.errors)
        return done.stdout.decode("utf-8").replace("\r\n", "\n")

    def read_csv(self, *args, typed="", code=0):
        return list(csv.reader(io.StringIO(self.run_command("--csv", *args, typed=typed, code=code), newline="")))

    def test_exit_codes(self):
        self.run_command(FITS, "300002471110003", code=0)
        self.run_command(FITS, WRONG, code=1)
        self.run_command(ZERO, code=1)
        self.run_command("--unknown", FITS, code=2)
        self.run_command("--lang", "fr", FITS, code=2)
        self.assertIn("--lang must be en or ar", self.errors)
        self.assertEqual(self.run_command(typed="", code=2), "")
        self.assertEqual(self.run_command(typed=" \n\n-\n", code=2), "")

    def test_plain_output(self):
        lines = self.run_command(FITS, "3100-0069-9600-003", code=1).splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0].split(None, 2), [FITS, "fits", words("matches")])
        self.assertEqual(lines[1].split(None, 2), [WRONG, "look_again", words("check_digit")])

    def test_standard_input_skips_empty_lines(self):
        typed = "\ufeff300 000 699 600 003 \r\n\r\n  \n-\n3E+14\u2028" + ZERO + "\u000b" + FITS
        lines = self.run_command(typed=typed, code=1).splitlines()
        self.assertEqual([line.split(None, 2)[:2] for line in lines],
                         [[FITS, "fits"], ["3E+14", "look_again"], [ZERO, "cannot_tell"], [FITS, "fits"]])

    def test_csv(self):
        typed = FITS + '\n300,000 "x"\n=1+1\n@x\n30000069960000\n'
        rows = self.read_csv(typed=typed, code=1)
        self.assertEqual(rows, [
            ["number", "answer", "reason", "message"],
            [FITS, "fits", "matches", words("matches")],
            ['300,000"x"', "look_again", "not_digits", words("not_digits")],
            ["'=1+1", "look_again", "not_digits", words("not_digits")],
            ["'@x", "look_again", "not_digits", words("not_digits")],
            ["30000069960000", "look_again", "length", "Digits found: 14. A VAT number has 15."],
        ])

    def test_arabic(self):
        typed = "٣٠٠٠٠٠٦٩٩٦٠٠٠٠٣\n" + WRONG
        lines = self.run_command("--lang", "ar", typed=typed, code=1).splitlines()
        self.assertEqual([line.split(None, 2) for line in lines],
                         [[FITS, "fits", words("matches", "ar")],
                          [WRONG, "look_again", words("check_digit", "ar")]])
        rows = self.read_csv("--lang", "ar", typed=typed, code=1)
        self.assertEqual(rows, [
            ["\ufeffnumber", "answer", "reason", "message"],
            [FITS, "fits", "matches", words("matches", "ar")],
            [WRONG, "look_again", "check_digit", words("check_digit", "ar")],
        ])

    def test_arabic_digits_alone_fit(self):
        self.run_command(typed="٣٠٠٠٠٠٦٩٩٦٠٠٠٠٣\n", code=0)


class CommandOnWindows(Command):
    """The same again, with the encoding that a Windows PC uses for files and pipes."""

    env = {"PYTHONIOENCODING": "cp1252"}


if __name__ == "__main__":
    unittest.main()
