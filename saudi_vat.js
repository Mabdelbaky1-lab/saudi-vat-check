/*
 * Catches typing mistakes in Saudi VAT numbers.
 *
 *     var result = saudiVat.check("300000699600003");
 *     saudiVat.message(result);
 *
 * One plain script for a browser, for Node and for macOS's jsc. It gives the
 * same answers as saudi_vat.py.
 *
 * The rule for the check digit is not official. We worked it out from numbers
 * that companies have published, and find_rule.py shows how. The check only
 * sees typing mistakes. It cannot tell whether a number is registered.
 */
var saudiVat = (function () {
  "use strict";

  // The same text as words.json. tests/test_javascript.py compares the two.
  const WORDS = {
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
  };

  // Numbers that technical documents use as examples: data/samples.csv.
  const SAMPLES = [
    "300000000000003", "300012345600003", "300123456700003", "310000000000003",
    "310098765400003", "310122393500003", "310123456700003", "311111111100003",
    "311111111101113", "311111111110013", "311111111111113", "312345678912343",
    "399999999800003", "399999999900003"
  ];

  // How many numbers are on our list (data/numbers.csv and data/misfits.csv),
  // and how many of them the rule fits.
  const COLLECTED = { all: 202, fitting: 200 };

  // Cleaning. The characters are listed one by one, because \s and \d do not
  // match the same characters in JavaScript and in Python.
  const INVISIBLE = /[\u00ad\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]/g;
  const ARABIC_AND_PERSIAN_DIGITS = /[\u0660-\u0669\u06f0-\u06f9]/g;
  const SPACES = "\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a" +
    "\u2028\u2029\u202f\u205f\u3000";
  const SPACES_AND_DASHES = new RegExp("[" + SPACES + "\u2010-\u2015\u2212-]", "g");
  const SHORTENED = /^[0-9]([.,\u066b][0-9]+)?[eE][+]?[0-9]+$/;
  const LINE_BREAK = /\r\n|[\n\v\f\r\u2028\u2029]/;

  // One weight for each of the first nine digits, and 1 for the tenth.
  const WEIGHTS = [3, 5, 7, 13, 17, 19, 23, 29, 31, 1];

  // Removes spaces at both ends. The built-in trim() knows other characters.
  function trim(text) {
    let start = 0;
    let end = text.length;
    while (start < end && SPACES.includes(text[start])) start += 1;
    while (end > start && SPACES.includes(text[end - 1])) end -= 1;
    return text.slice(start, end);
  }

  function findReason(number) {
    if (/[^0-9]/.test(number)) return "not_digits";
    if (number.length !== 15) return "length";
    if (number[0] !== "3" || number[14] !== "3") return "start_end";
    if (SAMPLES.includes(number)) return "sample";
    const total = WEIGHTS.reduce((sum, weight, i) => sum + weight * Number(number[i]), 0);
    const leftOver = total % 11;
    if (number[9] === "0" && leftOver <= 1) return "tenth_is_zero";
    return leftOver ? "check_digit" : "matches";
  }

  // Checks one VAT number, given as text or as a whole number.
  function check(text) {
    if (typeof text !== "string" && !Number.isInteger(text)) {
      throw new TypeError("check() needs text or a whole number");
    }
    // The codes run from U+0660 to U+0669 and U+06F0 to U+06F9, so the remainder by 16 is the digit.
    const trimmed = trim(String(text).replace(INVISIBLE, "")
      .replace(ARABIC_AND_PERSIAN_DIGITS, (digit) => String(digit.charCodeAt(0) % 16)));
    const shortened = SHORTENED.test(trimmed);
    const number = shortened ? trimmed : trimmed.replace(SPACES_AND_DASHES, "");
    const reason = shortened ? "shortened" : findReason(number);
    const answer = { matches: "fits", tenth_is_zero: "cannot_tell" }[reason] || "look_again";
    return { number, answer, reason, digits: number.replace(/[^0-9]/g, "").length };
  }

  // The reason in words, in English ("en") or Arabic ("ar").
  function message(result, lang = "en") {
    return WORDS.reasons[result.reason][lang].replace("{n}", String(result.digits));
  }

  // The answer in words.
  function label(answer, lang = "en") {
    return WORDS.answers[answer][lang];
  }

  // Checks text with one number per line. Skips empty lines, but counts them.
  function checkLines(text) {
    const results = [];
    text.split(LINE_BREAK).forEach((line, index) => {
      const result = check(line);
      if (result.number !== "") {
        results.push(Object.assign(result, { line: index + 1, typed: trim(line) }));
      }
    });
    return results;
  }

  // One cell of copied text. The apostrophe stops a spreadsheet from running it
  // as a formula, and the double quotes keep it from joining the rows after it.
  function cell(value) {
    const safe = /^[=+@-]/.test(value) ? "'" + value : value;
    return safe.includes('"') ? '"' + safe.replace(/"/g, '""') + '"' : safe;
  }

  // The results of checkLines as a table to paste into a spreadsheet.
  function toText(results, lang = "en") {
    const header = ["column_number", "column_answer", "column_reason"].map((key) => WORDS.page[key][lang]);
    const rows = results.map((result) => {
      const asTyped = ["not_digits", "shortened", "length"].includes(result.reason);
      const first = asTyped ? result.typed.replace(/\t/g, " ") : result.number;
      return [first, label(result.answer, lang), message(result, lang)];
    });
    return [header].concat(rows).map((row) => row.map(cell).join("\t")).join("\n");
  }

  return { check, message, label, checkLines, toText, WORDS, SAMPLES, COLLECTED };
})();

if (typeof module === "object" && module.exports) {
  module.exports = saudiVat;
}
