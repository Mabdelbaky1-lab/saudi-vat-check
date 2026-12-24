"""Tests for the page. A small stand-in, written below, plays the part of the browser."""

import csv
import io
import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

import engine

ROOT = Path(__file__).resolve().parent.parent
WORDS = json.loads((ROOT / "words.json").read_text(encoding="utf-8"))
SECURITY = ("default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
            "base-uri 'none'; form-action 'none'")
START, END = "/* saudi_vat.js: start */\n", "/* saudi_vat.js: end */\n"
LINKS = {"https://zatca.gov.sa/en/eServices/Pages/TaxpayerLookup.aspx",
         "https://zatca.gov.sa/ar/eServices/Pages/TaxpayerLookup.aspx",
         "https://github.com/Mabdelbaky1-lab/saudi-vat-check"}

FITS, WRONG, ZERO = "300000699600003", "300000693600003", "300000050000003"


def column(name):
    with open(ROOT / "data" / name, encoding="utf-8", newline="") as file:
        return [row["number"] for row in csv.DictReader(file)]


class Reader(HTMLParser):
    """Collects every element, the scripts, and the text that is not a script, a style or the title."""

    EMPTY = {"meta", "br", "hr", "input", "img", "link"}

    def __init__(self, text):
        super().__init__()
        self.elements, self.open = [], []
        self.title = self.script = self.other_text = ""
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.elements.append([tag, dict(attrs), self.open[-1] if self.open else None])
        if tag not in self.EMPTY:
            self.open.append(len(self.elements) - 1)

    def handle_endtag(self, tag):
        while self.elements[self.open.pop()][0] != tag:
            pass

    def handle_data(self, data):
        tag = self.elements[self.open[-1]][0] if self.open else ""
        if tag == "script":
            self.script += data
        elif tag == "title":
            self.title += data
        elif tag != "style":
            self.other_text += data


STAND_IN = r"""
// Just enough of a browser for the page's script. ELEMENTS lists the page's own
// elements as [tag, attributes, place of the parent in this list].
var focused = null, selected = null, copied = [], mayCopy = true, parts = {};

function Part(tag) {
  this.tag = tag; this.inside = []; this.parent = null; this.listeners = {};
  this.style = {}; this.hidden = false; this.value = "";
}
Object.defineProperty(Part.prototype, "textContent", {
  get: function () {
    return this.inside.map(function (x) { return typeof x === "string" ? x : x.textContent; }).join("");
  },
  set: function (text) { this.inside = text === "" ? [] : [String(text)]; }
});
Part.prototype.append = function () {
  for (var i = 0; i < arguments.length; i += 1) {
    if (arguments[i] instanceof Part) { arguments[i].parent = this; }
    this.inside.push(arguments[i] instanceof Part ? arguments[i] : String(arguments[i]));
  }
};
Part.prototype.remove = function () {
  this.parent.inside.splice(this.parent.inside.indexOf(this), 1);
  this.parent = null;
};
Part.prototype.focus = function () { focused = this; };
Part.prototype.select = function () { if (this.parent && !this.hidden) { selected = this; } };
Part.prototype.addEventListener = function (name, run) { this.listeners[name] = run; };

var all = ELEMENTS.map(function (element) {
  var part = new Part(element[0]);
  Object.keys(element[1]).forEach(function (name) { part[name] = element[1][name]; });
  part.hidden = "hidden" in element[1];
  if (part.id) { parts[part.id] = part; }
  return part;
});
ELEMENTS.forEach(function (element, i) { if (element[2] !== null) { all[element[2]].append(all[i]); } });
function first(tag) { return all.filter(function (part) { return part.tag === tag; })[0]; }

var document = {
  title: "",
  documentElement: first("html"),
  body: first("body"),
  getElementById: function (id) { return parts[id] || null; },
  createElement: function (tag) { return new Part(tag); },
  execCommand: function (name) {
    if (name !== "copy" || !selected || !selected.parent) { return false; }
    if (mayCopy) { copied.push(selected.value); }
    return mayCopy;
  }
};
var navigator = { language: LANGUAGE };
var window = { document: document, navigator: navigator };

// What a person does and sees.
function press(id) {
  if (parts[id].hidden) { throw new Error(id + " cannot be seen, so it cannot be pressed"); }
  focused = parts[id];
  parts[id].listeners.click({ preventDefault: function () {} });
}
function type(text) { parts.box.value = text; }
function keys(event) {
  event.preventDefault = function () {};
  parts.box.listeners.keydown(event);
}
function visible(x) { return typeof x === "string" ? x : x.hidden ? "" : x.inside.map(visible).join(""); }
function shown() {
  var texts = [document.title];
  (function look(part) {
    if (part.hidden) { return; }
    texts.push(visible(part));
    part.inside.forEach(function (x) { if (x instanceof Part) { look(x); } });
  })(document.body);
  return texts;
}
function rows() {
  return parts.rows.inside.map(function (row) {
    return [row.inside[0].textContent].concat(row.inside[1].inside.map(function (x) { return x.textContent; }));
  });
}
function state() {
  return { lang: document.documentElement.lang, dir: document.documentElement.dir, title: document.title,
           counts: parts.counts.textContent, note: parts.note.textContent, rows: rows(), box: parts.box.value,
           focus: focused && focused.id, copy: !parts.copy.hidden, table: !parts.table.hidden,
           shown: shown() };
}
"""


class ThePage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (ROOT / "index.html").read_text(encoding="utf-8")
        cls.page = Reader(cls.text)

    def play(self, steps, language="en-US", before=""):
        """Opens the page in the stand-in, takes the steps and returns what they return."""
        source = "\n".join((
            "var ELEMENTS = %s, LANGUAGE = %s;" % (json.dumps(self.page.elements), json.dumps(language)),
            STAND_IN, before, self.page.script, "function steps() {", steps, "}"))
        return engine.run(source, "steps()")


class TheFile(ThePage):
    def test_it_holds_an_exact_copy_of_the_script(self):
        copy = self.text.split(START)[1].split(END)[0]
        self.assertEqual(copy, (ROOT / "saudi_vat.js").read_text(encoding="utf-8"))

    def test_the_head(self):
        html = self.page.elements[0]
        self.assertEqual((html[0], html[1]["lang"], html[1]["dir"]), ("html", "en", "ltr"))
        self.assertEqual(self.page.title, WORDS["page"]["title"]["en"])
        metas = [attributes for tag, attributes, _ in self.page.elements if tag == "meta"]
        self.assertIn({"http-equiv": "Content-Security-Policy", "content": SECURITY}, metas)
        self.assertIn({"name": "format-detection", "content": "telephone=no"}, metas)
        viewport = [m["content"] for m in metas if m.get("name") == "viewport"]
        self.assertEqual(len(viewport), 1)
        self.assertIn("width=device-width", viewport[0])

    def test_labels_and_ids(self):
        ids = [attributes["id"] for _, attributes, _ in self.page.elements if "id" in attributes]
        self.assertEqual(sorted(ids), sorted(set(ids)))
        labels = [attributes["for"] for tag, attributes, _ in self.page.elements if tag == "label"]
        self.assertEqual(len(labels), 1)
        self.assertLessEqual(set(labels), set(ids))

    def test_the_box_the_buttons_and_the_table(self):
        box = [attributes for tag, attributes, _ in self.page.elements if tag == "textarea"]
        self.assertEqual(len(box), 1)
        for name, value in (("dir", "ltr"), ("inputmode", "text"), ("autocomplete", "off"), ("spellcheck", "false")):
            self.assertEqual(box[0][name], value)
        for tag, attributes, _ in self.page.elements:
            if tag == "button":
                self.assertEqual(attributes["type"], "button")
            if tag == "th":
                self.assertEqual(attributes["scope"], "col")
        for name in ("counts", "note"):
            status = [attributes for _, attributes, _ in self.page.elements if attributes.get("id") == name]
            self.assertEqual(status[0]["role"], "status")
            self.assertNotIn("hidden", status[0])

    def test_nothing_is_loaded(self):
        for tag, attributes, _ in self.page.elements:
            self.assertNotIn("src", attributes, tag)
        for word in ("<link", "@import", "url(", "fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon",
                     "import(", "innerHTML"):
            self.assertNotIn(word, self.text)

    def test_the_only_addresses_are_the_two_links(self):
        before, rest = self.text.split(START)
        outside = before + rest.split(END)[1]
        self.assertEqual(set(re.findall(r"""https?://[^"'\s<]*""", outside)), LINKS)
        for tag, attributes, _ in self.page.elements:
            if tag == "a":
                self.assertEqual((attributes["target"], attributes["rel"]), ("_blank", "noopener noreferrer"))

    def test_the_page_has_no_wording_of_its_own(self):
        self.assertEqual(self.page.other_text.strip(), "")


class InUse(ThePage):
    def test_every_word_is_shown_in_both_languages(self):
        fitting, all_numbers = len(column("numbers.csv")), len(column("numbers.csv")) + len(column("misfits.csv"))
        blanks = {"rule": {"{fit}": str(fitting), "{n}": str(all_numbers), "{rest}": str(all_numbers - fitting)},
                  "too_many": {"{n}": "1,001"}}
        for language, lang in (("en-US", "en"), ("ar-SA", "ar")):
            seen = self.play("""
              var seen = shown();
              press("check"); seen = seen.concat(shown());
              type(new Array(1002).join("%s\\n")); press("check"); seen = seen.concat(shown());
              press("copy"); seen = seen.concat(shown());
              mayCopy = false; press("copy"); return seen.concat(shown());""" % FITS, language)
            for name, text in WORDS["page"].items():
                if name != "column_reason":
                    expected = text[lang]
                    for blank, value in blanks.get(name, {}).items():
                        expected = expected.replace(blank, value)
                    with self.subTest(name, lang=lang):
                        self.assertNotIn("{", expected)
                        self.assertIn(expected, seen)

    def test_it_opens_in_the_language_of_the_browser(self):
        for language, lang, direction, other in (("ar-SA", "ar", "rtl", "en"), ("en-US", "en", "ltr", "ar"),
                                                 ("fr-FR", "en", "ltr", "ar")):
            with self.subTest(language):
                got = self.play("""var s = state(); s.other = parts["switch"].lang;
                                   s.official = parts.official.href; return s;""", language)
                self.assertEqual((got["lang"], got["dir"], got["title"], got["other"]),
                                 (lang, direction, WORDS["page"]["title"][lang], other))
                self.assertEqual(got["official"], "https://zatca.gov.sa/%s/eServices/Pages/TaxpayerLookup.aspx" % lang)
                self.assertEqual((got["rows"], got["counts"], got["note"]), ([], "", ""))
                self.assertFalse(got["copy"] or got["table"])

    def test_three_lines_give_three_rows_and_the_right_counts(self):
        got = self.play('type("%s\\n%s\\n%s"); press("check"); return state();' % (FITS, ZERO, WRONG))
        reasons = WORDS["reasons"]
        self.assertEqual(got["counts"], "Looks right: 1 · Look again: 1 · Can't tell: 1")
        self.assertEqual(got["rows"], [[WRONG, "Look again", reasons["check_digit"]["en"]],
                                       [ZERO, "Can't tell", reasons["tenth_is_zero"]["en"]],
                                       [FITS, "Looks right", reasons["matches"]["en"]]])
        self.assertTrue(got["copy"] and got["table"])

    def test_an_empty_box(self):
        for text in ("", " \n\n - "):
            got = self.play("type(%s); press('check'); return state();" % json.dumps(text))
            self.assertEqual((got["note"], got["focus"], got["rows"]), (WORDS["page"]["empty"]["en"], "box", []))
            self.assertFalse(got["copy"] or got["table"])

    def test_ctrl_enter_and_cmd_enter_do_the_same_as_the_button(self):
        for key in ("ctrlKey", "metaKey"):
            got = self.play('type("%s"); keys({ key: "Enter", %s: true }); return state();' % (FITS, key))
            self.assertEqual(got["counts"], "Looks right: 1 · Look again: 0 · Can't tell: 0")
        got = self.play('type("%s"); keys({ key: "Enter" }); return state();' % FITS)
        self.assertEqual(got["counts"], "")

    def test_clear(self):
        got = self.play('type("%s"); press("check"); press("copy"); press("clear"); return state();' % FITS)
        self.assertEqual((got["box"], got["rows"], got["counts"], got["note"], got["focus"]), ("", [], "", "", "box"))
        self.assertFalse(got["copy"] or got["table"])

    def test_switching_the_language_keeps_the_text_and_the_results(self):
        typed = "%s\n%s" % (FITS, WRONG)
        before, after, back = self.play("""
          type(%s); press("check"); press("copy");
          var before = state(); press("switch");
          var after = state(); press("switch");
          return [before, after, state()];""" % json.dumps(typed))
        reasons, page = WORDS["reasons"], WORDS["page"]
        self.assertEqual((before["lang"], before["dir"], before["title"]), ("en", "ltr", page["title"]["en"]))
        self.assertEqual((after["lang"], after["dir"], after["title"]), ("ar", "rtl", page["title"]["ar"]))
        self.assertEqual(after["rows"], [[WRONG, "يحتاج إلى مراجعة", reasons["check_digit"]["ar"]],
                                         [FITS, "يبدو صحيحًا", reasons["matches"]["ar"]]])
        self.assertEqual(after["counts"], "يبدو صحيحًا: 1 · يحتاج إلى مراجعة: 1 · لا يمكن الجزم: 0")
        self.assertEqual((before["note"], after["note"]), (page["copied"]["en"], page["copied"]["ar"]))
        self.assertEqual(after["box"], typed)
        before.pop("focus"), back.pop("focus")
        self.assertEqual(before, back)

    def test_html_is_shown_as_text(self):
        line = "<img src=x onerror=alert(1)>"
        got = self.play("""
          type(%s); press("check");
          var s = state();
          s.tags = parts.rows.inside[0].inside[0].inside.map(function (x) { return x.tag; });
          return s;""" % json.dumps(line))
        self.assertEqual(got["rows"], [[line, "Look again", WORDS["reasons"]["not_digits"]["en"]]])
        self.assertNotIn("img", got["tags"])

    def test_the_number_column(self):
        long_line = "x" * 41
        got = self.play("""
          type(%s); press("check");
          return parts.rows.inside.map(function (row) {
            var number = row.inside[0].inside[0];
            var lines = number.inside.filter(function (x) { return x instanceof Part && x.tag === "u"; });
            return [number.textContent, number.dir, lines.map(function (x) { return x.textContent; })];
          });""" % json.dumps("\n".join((WRONG, long_line, "x" * 40, " 3000-0069-9600 ", "3.00001E+14", FITS))))
        self.assertEqual(got, [[WRONG, "ltr", [WRONG[:10]]],
                               ["x" * 40 + "…", "ltr", []],
                               ["x" * 40, "ltr", []],
                               ["3000-0069-9600", "ltr", []],
                               ["3.00001E+14", "ltr", []],
                               [FITS, "ltr", []]])

    def test_five_thousand_lines(self):
        lines = column("numbers.csv") * 25
        lines[3999] = WRONG
        self.assertEqual(len(lines), 5000)
        got = self.play("""
          type(%s); press("check"); press("copy");
          var s = state(); s.copied = copied; return s;""" % json.dumps("\n".join(lines)))
        self.assertEqual(len(got["rows"]), 1000)
        self.assertEqual(got["rows"][0][:2], [WRONG, "Look again"])
        self.assertEqual([row[0] for row in got["rows"][1:]], lines[:999])
        self.assertIn(WORDS["page"]["too_many"]["en"].replace("{n}", "5,000"), got["shown"])
        self.assertEqual(got["counts"], "Looks right: 4,999 · Look again: 1 · Can't tell: 0")
        table = list(csv.reader(io.StringIO(got["copied"][0]), dialect="excel-tab"))
        self.assertEqual(table[0], ["Number", "Result", "Reason"])
        self.assertEqual([row[0] for row in table[1:]], lines)
        fewer = self.play('type(%s); press("check"); return state();' % json.dumps("\n".join(lines[:1000])))
        self.assertEqual(len(fewer["rows"]), 1000)
        self.assertFalse([text for text in fewer["shown"] if "Showing" in text])

    def test_copying(self):
        page = WORDS["page"]
        clipboard = """navigator.clipboard = { writeText: function (text) {
          return { then: function (yes, no) { if (%s) { copied.push("clipboard: " + text); yes(); } else { no(); } } };
        } };"""
        steps = """
          type("%s"); press("check"); mayCopy = %s; press("copy");
          var s = state(); s.copied = copied; s.last = document.body.inside.slice(-1)[0].tag;
          press("check"); s.after = parts.note.textContent; return s;"""
        text = "Number\tResult\tReason\n%s\tLooks right\tThe check digit matches." % FITS
        for before, may_copy, copied, note in (
                (clipboard % "true", "true", ["clipboard: " + text], "copied"),
                (clipboard % "false", "true", [text], "copied"),
                (clipboard % "false", "false", [], "copy_failed"),
                ("", "true", [text], "copied"),
                ("", "false", [], "copy_failed")):
            with self.subTest(clipboard=before, may_copy=may_copy):
                got = self.play(steps % (FITS, may_copy), before=before)
                self.assertEqual((got["copied"], got["note"]), (copied, page[note]["en"]))
                self.assertEqual((got["focus"], got["after"]), ("copy", ""))
                self.assertNotEqual(got["last"], "textarea")


if __name__ == "__main__":
    unittest.main()
