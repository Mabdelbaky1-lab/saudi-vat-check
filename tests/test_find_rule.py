"""Tests for find_rule.py: does the published list really give one rule?"""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT))

from find_rule import evidence, load_numbers, solve  # noqa: E402


class FindRule(unittest.TestCase):
    def setUp(self):
        self.numbers = load_numbers(DATA / "numbers.csv")

    def test_only_eleven_gives_a_rule(self):
        self.assertEqual(solve(self.numbers, 11), [2, 6, 4, 9, 5, 3, 10, 4, 2])
        for p in (7, 13, 17, 19, 23, 29, 31, 37, 97):
            self.assertIsNone(solve(self.numbers, p), p)

    def test_that_rule_is_the_primes_from_3_to_31_without_11(self):
        primes = (3, 5, 7, 13, 17, 19, 23, 29, 31)
        expected = [-3 * primes[0] % 11] + [-w % 11 for w in primes[1:]]
        self.assertEqual(solve(self.numbers, 11), expected)

    def test_too_few_numbers_give_no_rule(self):
        self.assertIsNone(solve(self.numbers[:8], 11))

    def test_evidence(self):
        e = evidence(self.numbers)
        self.assertEqual(e["collected"], len(self.numbers))
        self.assertEqual(e["first_rows_needed"], 12)
        self.assertEqual(e["predicted_by_first_rows"], e["collected"] - 12)
        self.assertEqual(e["predicted_when_left_out"], e["collected"])
        self.assertEqual(e["typos_tried"], 81 * e["collected"])
        self.assertEqual(e["typos_noticed"], e["typos_tried"])
        self.assertEqual(e["swaps_noticed"], e["swaps_tried"])
        self.assertEqual(e["zeros_seen"], 0)
        self.assertEqual(e["zeros_expected"], round(e["collected"] / 11, 1))


class Printed(unittest.TestCase):
    """What `python3 find_rule.py` prints."""

    @classmethod
    def setUpClass(cls):
        cls.printed = subprocess.run([sys.executable, str(ROOT / "find_rule.py")], stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, encoding="utf-8")

    def test_it_prints_the_counts(self):
        self.assertEqual((self.printed.returncode, self.printed.stderr), (0, ""))
        numbers = load_numbers(DATA / "numbers.csv")
        misfits = load_numbers(DATA / "misfits.csv")
        e = evidence(numbers)
        first = self.printed.stdout.split("\n\n")[0]
        for count in (len(numbers) + len(misfits), len(numbers), len(misfits)):
            self.assertIn(str(count), first)
        self.assertIn("data/misfits.csv", first)
        for key in ("first_rows_needed", "predicted_by_first_rows", "predicted_when_left_out",
                    "typos_tried", "typos_noticed", "swaps_tried", "swaps_noticed", "zeros_seen"):
            self.assertIn("{:,}".format(e[key]), self.printed.stdout, key)
        self.assertIn("3, 5, 7, 13, 17, 19, 23, 29", self.printed.stdout)

    def test_it_never_prints_a_number_or_a_tenth_digit_of_one(self):
        self.assertNotRegex(self.printed.stdout, r"[0-9]{9}")


if __name__ == "__main__":
    unittest.main()
