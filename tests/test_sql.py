"""Tests for saudi_vat.sql, in SQLite."""

import json
import re
import sqlite3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(ROOT))

from find_rule import load_numbers  # noqa: E402

QUERY = (ROOT / "saudi_vat.sql").read_text(encoding="utf-8")
CASES = json.loads((ROOT / "tests" / "cases.json").read_text(encoding="utf-8"))["cases"]


class Sql(unittest.TestCase):
    def ask(self, values, column="vat_number", query=QUERY, table="suppliers", id_column="id"):
        """Put the values in a table and return the (answer, reason) that the query gives for each one."""
        database = sqlite3.connect(":memory:")
        self.addCleanup(database.close)
        database.execute("CREATE TABLE %s (%s INTEGER PRIMARY KEY, %s)" % (table, id_column, column))
        database.executemany("INSERT INTO %s VALUES (?, ?)" % table, enumerate(values, 1))
        cursor = database.execute(query)
        self.assertEqual([part[0] for part in cursor.description], ["id", "vat_number", "answer", "reason"])
        rows = cursor.fetchall()

        # Every row of the table comes back exactly once, with its value unchanged.
        found = {row[0]: row for row in rows}
        self.assertEqual(len(rows), len(values))
        self.assertEqual(sorted(found), list(range(1, len(values) + 1)))
        stored = dict(database.execute("SELECT * FROM %s" % table))
        self.assertEqual({number: row[1] for number, row in found.items()}, stored)
        return [found[number][2:] for number in sorted(found)]

    def test_every_marked_case(self):
        cases = [case for case in CASES if case["sql"]]
        self.assertGreater(len(cases), 40)
        for case, found in zip(cases, self.ask([case["text"] for case in cases])):
            with self.subTest(case["why"], text=case["text"]):
                self.assertEqual(found, (case["answer"], case["reason"]))

    def test_missing_and_empty(self):
        self.assertEqual(self.ask([None, ""]), [("look_again", "length")] * 2)

    def test_stored_as_an_integer(self):
        numbers = [300000699600003, 310000699600003, 300000050000003, 30000069960000]
        expected = [("fits", "matches"), ("look_again", "check_digit"),
                    ("cannot_tell", "tenth_is_zero"), ("look_again", "length")]
        for column in ("vat_number", "vat_number INTEGER", "vat_number TEXT", "vat_number NUMERIC"):
            with self.subTest(column):
                self.assertEqual(self.ask(numbers, column), expected)

    def test_stored_with_decimals(self):
        self.assertEqual(self.ask([300000699600003.0], "vat_number REAL"), [("look_again", "not_digits")])

    def test_every_collected_number_fits(self):
        numbers = load_numbers(DATA / "numbers.csv")
        self.assertEqual(self.ask(numbers), [("fits", "matches")] * len(numbers))

    def test_every_row_comes_back_exactly_once(self):
        # ask() checks this too. Here the table also has the same number twice, and it is empty once.
        self.assertEqual(len(self.ask(["300000699600003", "300000699600003", None, None, "", "x"])), 6)
        self.assertEqual(self.ask([]), [])

    def test_the_example_for_another_table(self):
        example = re.search(r"^-- +(WITH suppliers AS .*,)$", QUERY, re.M).group(1)
        query, changes = re.subn(r"^WITH\b", lambda _: example, QUERY, flags=re.M)
        self.assertEqual(changes, 1)
        self.assertEqual(self.ask(["300000699600003", None], "tax_number", query, "customers", "code"),
                         [("fits", "matches"), ("look_again", "length")])


if __name__ == "__main__":
    unittest.main()
