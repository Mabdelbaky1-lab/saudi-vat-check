"""Shows where the check digit rule for Saudi VAT numbers comes from.

Run it with: python3 find_rule.py

It reads the published VAT numbers in data/numbers.csv and asks one question:
is there a fixed way to work out the tenth digit from the nine before it?
The rule it finds is not official. We found no published formula.
"""

import csv
from pathlib import Path
from typing import Optional

DATA = Path(__file__).resolve().parent / "data"


def load_numbers(path) -> list[str]:
    """Return the `number` column of a CSV file, in file order."""
    with open(path, encoding="utf-8", newline="") as file:
        return [row["number"] for row in csv.DictReader(file)]


def solve(numbers: list[str], p: int) -> Optional[list[int]]:
    """Find [c, w2, w3, ..., w9] for the prime p.

    For every number the tenth digit must equal c + w2*d2 + ... + w9*d9 modulo
    p, where d2 to d9 are its second to ninth digits. The first digit is always
    3, so its share is part of c.

    Returns None if no such list exists, or if more than one does.
    """
    # Each number is one equation: 1*c + d2*w2 + ... + d9*w9 = d10.
    rows = [[1] + [int(digit) % p for digit in number[1:10]] for number in numbers]
    for column in range(9):
        found = next((i for i in range(column, len(rows)) if rows[i][column]), None)
        if found is None:
            return None  # these numbers leave more than one answer open
        rows[column], rows[found] = rows[found], rows[column]
        inverse = pow(rows[column][column], -1, p)
        pivot = rows[column] = [value * inverse % p for value in rows[column]]
        for i, row in enumerate(rows):
            if i != column and row[column]:
                rows[i] = [(value - row[column] * other) % p for value, other in zip(row, pivot)]
    if any(row[9] for row in rows[9:]):
        return None  # these numbers contradict each other
    return [row[9] for row in rows[:9]]


def follows(rule: list[int], number: str, p: int = 11) -> bool:
    """Tell whether the tenth digit of a number is the one the rule gives."""
    c, *weights = rule
    total = c + sum(w * int(digit) for w, digit in zip(weights, number[1:9]))
    return total % p == int(number[9])


def evidence(numbers: list[str]) -> dict:
    """Count how well the rule that these numbers give stands up."""
    rule = solve(numbers, 11)

    first = 1
    while solve(numbers[:first], 11) is None:
        first += 1
    first_rule = solve(numbers[:first], 11)

    left_out = 0
    for i, number in enumerate(numbers):
        other_rule = solve(numbers[:i] + numbers[i + 1:], 11)
        left_out += other_rule is not None and follows(other_rule, number)

    typos = [
        number[:i] + digit + number[i + 1:]
        for number in numbers
        for i in range(1, 10)
        for digit in "0123456789"
        if digit != number[i]
    ]
    swaps = [
        number[:i] + number[i + 1] + number[i] + number[i + 2:]
        for number in numbers
        for i in range(1, 9)
        if number[i] != number[i + 1]
    ]
    return {
        "collected": len(numbers),
        "first_rows_needed": first,
        "predicted_by_first_rows": sum(follows(first_rule, n) for n in numbers[first:]),
        "predicted_when_left_out": left_out,
        "typos_tried": len(typos),
        "typos_noticed": sum(not follows(rule, n) for n in typos),
        "swaps_tried": len(swaps),
        "swaps_noticed": sum(not follows(rule, n) for n in swaps),
        "zeros_seen": sum(n[9] == "0" for n in numbers),
        "zeros_expected": round(len(numbers) / 11, 1),
    }


def primes(first: int, last: int) -> list[int]:
    """Return the prime numbers from first to last."""
    return [n for n in range(max(first, 2), last + 1) if all(n % d for d in range(2, n))]


def main() -> None:
    numbers = load_numbers(DATA / "numbers.csv")
    misfits = load_numbers(DATA / "misfits.csv")
    everything = numbers + misfits
    working = [p for p in primes(7, 199) if solve(numbers, p)]
    if working != [11]:
        raise SystemExit("Expected a rule for 11 only, but found one for: %s" % working)

    rule = solve(numbers, 11)
    weights = [p for p in primes(3, 31) if p != 11]
    if rule != [-3 * weights[0] % 11] + [-w % 11 for w in weights[1:]]:
        raise SystemExit("The rule is no longer the primes from 3 to 31 without 11.")

    fitting = sum(follows(rule, n) for n in everything)
    e = evidence(numbers)
    say = "\n".join([
        "There are {all:,} Saudi VAT numbers on our list, all published by companies or in",
        "public documents. {fitting:,} of them follow the rule below. The other {rest:,} do not. They",
        "are in data/misfits.csv, with what we found out about each one.",
        "",
        "The rule was found with the {collected:,} numbers in data/numbers.csv. It is not official:",
        "we found no published formula.",
        "",
        "Finding the rule",
        "",
        "We looked for nine fixed weights that give the tenth digit from the nine digits",
        "before it, counting in remainders of a prime number. We tried every prime from",
        "7 to 199. Only 11 works, and for 11 there is exactly one rule:",
        "",
        "  Multiply the first nine digits by {weights}.",
        "  Add the results, then add the tenth digit.",
        "  The total divides by 11 with nothing left over.",
        "",
        "These weights are the prime numbers from 3 to 31 in order, without 11.",
        "",
        "Testing the rule",
        "",
        "- The first {first_rows_needed:,} rows of the file are enough to find it. That first rule then",
        "  gives the right tenth digit for {predicted_by_first_rows:,} of the other {others:,} numbers.",
        "- We also left out each number once and found the rule with the rest. It gave",
        "  the right tenth digit for {predicted_when_left_out:,} of {collected:,} numbers.",
        "- We changed one digit at a time, from the second to the tenth. The rule",
        "  noticed {typos_noticed:,} of {typos_tried:,} mistakes.",
        "- We swapped neighbours that differ, from the second digit to the tenth. The",
        "  rule noticed {swaps_noticed:,} of {swaps_tried:,} swaps.",
        "",
        "What we don't know",
        "",
        "Numbers with 0 as their tenth digit: {zeros_seen:,}. If all eleven remainders were equally",
        "common, there would be about {zeros_expected}. So we can't tell what happens there.",
    ])
    print(say.format(
        all=len(everything),
        fitting=fitting,
        rest=len(everything) - fitting,
        others=e["collected"] - e["first_rows_needed"],
        weights=", ".join(map(str, weights[:-1])) + " and " + str(weights[-1]),
        **e
    ))


if __name__ == "__main__":
    main()
