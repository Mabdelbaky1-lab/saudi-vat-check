#!/usr/bin/env python3
"""Catches typing mistakes in Saudi VAT numbers.

In a program:

    from saudi_vat import check, message
    result = check("300000699600003")
    print(result.answer, message(result))

As a command, with the numbers as arguments or one per line on standard input:

    python3 saudi_vat.py 300000699600003

The rule for the check digit is not official. We worked it out from numbers that
companies have published, and find_rule.py shows how. The check only sees typing
mistakes. It cannot tell whether a number is registered.
"""

import argparse
import csv
import re
import sys
from typing import NamedTuple, Union

# The same text as words.json. tests/test_python.py compares the two.
WORDS = {
  "answers": {
    "fits": { "en": "Looks right", "ar": "يبدو صحيحًا" },
    "look_again": { "en": "Look again", "ar": "يحتاج إلى مراجعة" },
    "cannot_tell": { "en": "Can't tell", "ar": "لا يمكن الجزم" }
  },
  "reasons": {
    "matches": {
      "en": "The check digit matches.",
      "ar": "رقم التحقق مطابق."
    },
    "shortened": {
      "en": "A spreadsheet has shortened this number. Format the cell as a number with no decimals, then copy it again.",
      "ar": "اختصر برنامج جداول البيانات هذا الرقم. نسّق الخلية كرقم بدون منازل عشرية، ثم انسخه من جديد."
    },
    "not_digits": {
      "en": "It contains something other than digits.",
      "ar": "يحتوي على حروف أو رموز غير الأرقام."
    },
    "length": {
      "en": "Digits found: {n}. A VAT number has 15.",
      "ar": "عدد الخانات: {n}. الرقم الضريبي من 15 خانة."
    },
    "start_end": {
      "en": "A Saudi VAT number starts and ends with 3.",
      "ar": "يبدأ الرقم الضريبي السعودي بالرقم 3 وينتهي به."
    },
    "sample": {
      "en": "This is a sample number from technical documents.",
      "ar": "هذا رقم تجريبي من مستندات فنية."
    },
    "check_digit": {
      "en": "There seems to be a mistake in the first ten digits. Compare them with the invoice or the VAT certificate.",
      "ar": "يبدو أن في الخانات العشر الأولى من اليسار خطأً. قارنها بالفاتورة أو بشهادة ضريبة القيمة المضافة."
    },
    "tenth_is_zero": {
      "en": "We haven't seen a real number with 0 as its tenth digit. Check it on the tax authority's page.",
      "ar": "لم نجد رقمًا حقيقيًا خانته العاشرة صفر. تحقق من هذا الرقم في موقع هيئة الزكاة والضريبة والجمارك."
    }
  },
  "page": {
    "title": { "en": "Saudi VAT number check", "ar": "فحص الرقم الضريبي السعودي" },
    "intro": {
      "en": "Catch typing mistakes in Saudi VAT numbers before they reach an invoice or a supplier list.",
      "ar": "اكتشف أخطاء الكتابة في الأرقام الضريبية السعودية قبل أن تصل إلى فاتورة أو قائمة موردين."
    },
    "label": { "en": "VAT numbers, one per line", "ar": "الأرقام الضريبية، رقم في كل سطر" },
    "check": { "en": "Check", "ar": "افحص" },
    "clear": { "en": "Clear", "ar": "امسح الكل" },
    "copy": { "en": "Copy results", "ar": "انسخ النتائج" },
    "copied": {
      "en": "Copied. If your spreadsheet shortens the numbers, format the column as a number with no decimals.",
      "ar": "تم النسخ. إذا اختصر برنامج جداول البيانات الأرقام، فنسّق العمود كرقم بدون منازل عشرية."
    },
    "copy_failed": {
      "en": "Your browser blocked copying. Select the results and copy them yourself.",
      "ar": "منع المتصفح النسخ. حدد النتائج وانسخها بنفسك."
    },
    "empty": { "en": "Type or paste at least one number.", "ar": "اكتب رقمًا واحدًا على الأقل أو الصقه." },
    "column_number": { "en": "Number", "ar": "الرقم" },
    "column_answer": { "en": "Result", "ar": "النتيجة" },
    "column_reason": { "en": "Reason", "ar": "السبب" },
    "too_many": {
      "en": "Showing 1,000 of {n}, starting with the ones to look at again. Copy the results to get them all.",
      "ar": "تظهر هنا 1,000 نتيجة من أصل {n}، تبدأ بما يحتاج إلى مراجعة. انسخ النتائج للحصول عليها كلها."
    },
    "limits_title": { "en": "What this can't tell you", "ar": "ما لا تكشفه هذه الأداة" },
    "limit_registered": {
      "en": "Whether the number is registered or still active. Look it up on the tax authority's page for that.",
      "ar": "ما إذا كان الرقم مسجلًا أو ما زال ساريًا. للتأكد من ذلك، ابحث عنه في موقع هيئة الزكاة والضريبة والجمارك."
    },
    "limit_last_digits": {
      "en": "Whether digits 11 to 14 are right. The check digit doesn't cover them.",
      "ar": "ما إذا كانت الخانات من 11 إلى 14 صحيحة، لأن رقم التحقق لا يشملها."
    },
    "limit_chance": {
      "en": "Whether a number is made up. About 1 in 12 made-up numbers looks right by chance.",
      "ar": "ما إذا كان الرقم مختلقًا، لأن نحو رقم واحد من كل 12 رقمًا مختلقًا يبدو صحيحًا بالصدفة."
    },
    "rule_title": { "en": "Where the rule comes from", "ar": "من أين جاءت طريقة الحساب؟" },
    "rule": {
      "en": "The tenth digit is a check digit, calculated from the nine before it. We found no official explanation of how, so we worked out this rule from numbers that companies have published. It fits {fit} of the {n} on our list. The full list is on GitHub, including the {rest} that don't fit.",
      "ar": "الخانة العاشرة من اليسار هي رقم التحقق، وتُحسب من الخانات التسع التي قبلها. لم نجد شرحًا رسميًا لطريقة الحساب، فاستنتجناها من أرقام نشرتها الشركات. وهي تنطبق على {fit} من أصل {n} من الأرقام في قائمتنا. القائمة كاملة على GitHub، وفيها أيضًا الأرقام التي لا تنطبق عليها، وعددها {rest}."
    },
    "private": { "en": "The numbers you type are not sent anywhere.", "ar": "الأرقام التي تكتبها لا تُرسل إلى أي مكان." },
    "independent": {
      "en": "This is an independent project. It is not connected to ZATCA, the tax authority.",
      "ar": "هذا مشروع مستقل، ولا يتبع هيئة الزكاة والضريبة والجمارك."
    },
    "official": {
      "en": "Look a number up on the tax authority's page",
      "ar": "ابحث عن رقم في موقع الهيئة"
    },
    "code": { "en": "Code and data on GitHub", "ar": "الشفرة المصدرية والبيانات على GitHub" },
    "switch": { "en": "العربية", "ar": "English" }
  }
}

# Numbers that technical documents use as examples: data/samples.csv.
SAMPLES = frozenset([
    "300000000000003", "300012345600003", "300123456700003", "310000000000003",
    "310098765400003", "310122393500003", "310123456700003", "311111111100003",
    "311111111101113", "311111111110013", "311111111111113", "312345678912343",
    "399999999800003", "399999999900003",
])

# Cleaning. The characters are listed one by one, because \s and \d do not match
# the same characters in Python and in JavaScript.
_INVISIBLE = re.compile("[\u00ad\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]")
_SPACES = ("\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
           "\u2028\u2029\u202f\u205f\u3000")
_SPACES_AND_DASHES = re.compile("[" + _SPACES + "\u2010-\u2015\u2212-]")
_ORDINARY_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩" "۰۱۲۳۴۵۶۷۸۹", "0123456789" "0123456789")
_SHORTENED = re.compile("[0-9]([.,\u066b][0-9]+)?[eE][+]?[0-9]+")
_LINE_BREAK = re.compile("\r\n|[\n\v\f\r\u2028\u2029]")

# One weight for each of the first nine digits, and 1 for the tenth.
_WEIGHTS = (3, 5, 7, 13, 17, 19, 23, 29, 31, 1)


class Result(NamedTuple):
    """What check() found out."""

    number: str  # the cleaned text
    answer: str  # "fits", "look_again" or "cannot_tell"
    reason: str  # a key of WORDS["reasons"]
    digits: int  # how many of 0 to 9 the cleaned text contains


def _clean(text: str) -> tuple:
    """Return the cleaned text, and whether a spreadsheet has shortened it."""
    text = _INVISIBLE.sub("", text).translate(_ORDINARY_DIGITS).strip(_SPACES)
    if _SHORTENED.fullmatch(text):
        return text, True
    return _SPACES_AND_DASHES.sub("", text), False


def _find_reason(number: str) -> str:
    if re.search("[^0-9]", number):
        return "not_digits"
    if len(number) != 15:
        return "length"
    if number[0] != "3" or number[14] != "3":
        return "start_end"
    if number in SAMPLES:
        return "sample"
    left_over = sum(weight * int(digit) for weight, digit in zip(_WEIGHTS, number)) % 11
    if number[9] == "0" and left_over in (0, 1):
        return "tenth_is_zero"
    return "check_digit" if left_over else "matches"


def check(text: Union[str, int]) -> Result:
    """Check one VAT number, given as text or as a whole number."""
    if isinstance(text, bool) or not isinstance(text, (str, int)):
        raise TypeError("check() needs text or a whole number, not " + type(text).__name__)
    number, shortened = _clean(str(text))
    reason = "shortened" if shortened else _find_reason(number)
    answer = {"matches": "fits", "tenth_is_zero": "cannot_tell"}.get(reason, "look_again")
    return Result(number, answer, reason, len(re.findall("[0-9]", number)))


def message(result: Result, lang: str = "en") -> str:
    """Return the reason in words, in English ("en") or Arabic ("ar")."""
    return WORDS["reasons"][result.reason][lang].replace("{n}", str(result.digits))


def _safe(value: str) -> str:
    """Stop a spreadsheet from running a value as a formula."""
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Catches typing mistakes in Saudi VAT numbers. The rule is not official.",
        epilog="The exit code is 0 if every number fits, 1 if any does not, and 2 if there was nothing to check.")
    parser.add_argument("numbers", nargs="*", metavar="number",
                        help="a VAT number; without any, they are read from standard input, one per line")
    parser.add_argument("--lang", default="en", metavar="en|ar", help="the language of the reasons")
    parser.add_argument("--csv", action="store_true", help="print a table for a spreadsheet")
    options = parser.parse_args()
    if options.lang not in ("en", "ar"):
        parser.error("--lang must be en or ar")

    # Windows uses another encoding for files and pipes.
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    lines = options.numbers or _LINE_BREAK.split(sys.stdin.read())
    results = [result for result in map(check, lines) if result.number]
    if not results:
        parser.error("there was nothing to check")

    if options.csv:
        if options.lang == "ar":
            sys.stdout.write("\ufeff")  # without this mark, Excel shows the Arabic as nonsense
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["number", "answer", "reason", "message"])
        for result in results:
            writer.writerow([_safe(result.number), result.answer, result.reason, message(result, options.lang)])
    else:
        for result in results:
            print("%s  %-11s  %s" % (result.number, result.answer, message(result, options.lang)))
    return 0 if all(result.answer == "fits" for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
