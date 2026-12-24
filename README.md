# Saudi VAT number check

[العربية](#العربية)

This tool catches typing mistakes in Saudi VAT numbers before they reach an invoice or a supplier list. It works offline, as a page in Arabic and English and as small scripts for Python, JavaScript and SQL.

For example, the invoice says `300000699600003` and you type `310000699600003`. The tool answers:

> **Look again.** There seems to be a mistake in the first ten digits. Compare them with the invoice or the VAT certificate.

It can do this because the tenth digit is a check digit, calculated from the nine before it. The rule for that calculation is not official. We found no published formula, so we worked the rule out from numbers that companies have published.

## How to use it

### The page

On GitHub, press Code and then Download ZIP. Unzip the file and open `index.html` in a browser. Type or paste your numbers, one per line, and press Check. They are not sent anywhere. With Copy results you can paste the answers into a spreadsheet.

### Python

Put [`saudi_vat.py`](saudi_vat.py) next to your own script. It needs Python 3.9 or later and nothing else.

```python
from saudi_vat import check, message

result = check("310000699600003")
print(result.answer)
print(message(result))
```

```text
look_again
There seems to be a mistake in the first ten digits. Compare them with the invoice or the VAT certificate.
```

The answer is always `fits`, `look_again` or `cannot_tell`. `message(result, "ar")` gives the reason in Arabic.

The same file is also a command:

```shell
python3 saudi_vat.py 300000699600003 310000699600003
```

```text
300000699600003  fits         The check digit matches.
310000699600003  look_again   There seems to be a mistake in the first ten digits. Compare them with the invoice or the VAT certificate.
```

Without numbers, it reads them from standard input, one per line. Add `--csv` for a table that a spreadsheet can open, or `--lang ar` for the reasons in Arabic.

### JavaScript

[`saudi_vat.js`](saudi_vat.js) gives the same answers. In a web page, load it with a `<script>` tag. In Node:

```javascript
const saudiVat = require("./saudi_vat.js");

const result = saudiVat.check("310000699600003");
console.log(result.answer);
console.log(saudiVat.message(result));
```

```text
look_again
There seems to be a mistake in the first ten digits. Compare them with the invoice or the VAT certificate.
```

### SQL

[`saudi_vat.sql`](saudi_vat.sql) is one query for SQLite. It reads a table called `suppliers`. The comment at the top shows how to use it with your own table. Take these three rows:

```sql
CREATE TABLE suppliers (id INTEGER, vat_number TEXT);
INSERT INTO suppliers VALUES
  (1, '300000699600003'),
  (2, '310000699600003'),
  (3, NULL);
```

The query gives:

| id | vat_number | answer | reason |
| --- | --- | --- | --- |
| 1 | 300000699600003 | fits | matches |
| 2 | 310000699600003 | look_again | check_digit |
| 3 | | look_again | length |

It does less than the others. For example, it does not read Arabic digits. We tested it in SQLite only.

## How sure is the rule?

It fits 200 of the 202 VAT numbers on our list. The list comes from companies' own websites and from documents published for the stock market. We tested the rule in four ways:

- The first 12 numbers are enough to find it. The rule they give then predicts the right tenth digit for 188 of the other 188.
- We left out each number once and worked out the rule from the rest. It gave the right tenth digit for 200 of 200.
- We changed one digit at a time, from the second to the tenth. The rule noticed 16,200 of 16,200 mistakes.
- We swapped neighbours that differ, from the second digit to the tenth. The rule noticed 1,277 of 1,277 swaps.

These tests used the 200 numbers that fit. The other 2 are described below.

### Three real typing mistakes

People type or copy VAT numbers into long documents, so mistakes can happen there. We know of three in published documents, and the rule notices all three.

1. One company's document gives its VAT number as `300275171900003`. The Arabic version of the same document prints that number once and `300278171900003` once. They differ in one digit. Both versions also give the company's ten-digit tax number, `3002781719`. As far as we can tell, a VAT number starts with that tax number. So the first one is the typing mistake, and the second one, which fits the rule, is right.
2. Another document prints a company's tax number as `3001534796`, right beside its VAT number, `300153469600003`. On a later page it prints `3001534696`, which matches.
3. A third document prints a tax number as `3101032957` on one page and as `3101042957` on another. The second one matches the company's VAT number, `310104295700003`.

The rule only needs the first ten digits, so it notices the mistakes in the tax numbers too. We did not search for such mistakes systematically, so we cannot say how common they are.

### The two numbers that do not fit

- `300275171900003` is the first typing mistake above.
- `310572152900003` looks like a typing mistake too, but that isn't proven. It appears once in one document, we found no second source for it, and the tax authority's lookup had no data for it on 24 December 2026. The same search did find a number that we know is real.

Both are in [`data/misfits.csv`](data/misfits.csv), with links to the documents.

## What it can't tell you

- Whether a number is registered or still active. Look it up on the [tax authority's page](https://zatca.gov.sa/en/eServices/Pages/TaxpayerLookup.aspx) for that.
- Whether digits 11 to 14 are right. The check digit doesn't cover them.
- Whether the 3rd and 8th digits are swapped, or the 7th and 10th. The rule treats the two digits of each pair the same way.
- Whether a number is made up. About 1 in 12 made-up numbers looks right by chance.
- Whether a number with 0 as its tenth digit is right. We haven't seen a real one, so this is where the tool can answer "Can't tell".

## How the rule was found

A [sheet that Saudi Arabia supplied to the OECD](https://www.oecd.org/content/dam/oecd/en/topics/policy-issue-focus/aeoi/saudi-arabia-tin.pdf) says that the last digit of the ten-digit tax number is a check digit. It does not say how to calculate it. If a VAT number starts with that tax number, its tenth digit is the same check digit.

Many check digits work like this: multiply every digit by a fixed weight, add the results, and look at what is left over after dividing by a prime number. We tried every prime from 7 to 199 and let the published numbers decide the weights. Only 11 works, and for 11 there is exactly one rule:

> Multiply the first nine digits by 3, 5, 7, 13, 17, 19, 23, 29 and 31. Add the results, then add the tenth digit. The total must divide by 11 with nothing left over.

For `300000699600003` that is 3×3 + 6×23 + 9×29 + 9×31 + 6 = 693, and 693 is 63 × 11. The zeros add nothing.

The weights are the prime numbers from 3 to 31 in order, without 11. Vietnam's tax number uses the same list in reverse.

One question is still open. None of our 200 numbers has 0 as its tenth digit. If all eleven remainders were equally common, there would be about 18.

You can repeat this with one command. It finds the rule again and runs the four tests:

```shell
python3 find_rule.py
```

It reads [`data/numbers.csv`](data/numbers.csv), which also says where we found each number. We collected them from public pages and documents on 24 December 2026, not from the tax authority's website. We left out 72 others that we saw on websites, mostly of small businesses and online shops, because some may belong to private individuals. All 72 fit the rule.

## Sources

- ZATCA, the tax authority: [Electronic Invoice XML Implementation Standard](https://zatca.gov.sa/ar/E-Invoicing/SystemsDevelopers/Documents/20230519_ZATCA_Electronic_Invoice_XML_Implementation_Standard_%20vF.pdf), 19 May 2023. A VAT number has 15 digits, and the first and last are 3 (rule BR-KSA-40).
- OECD: [sheet supplied by Saudi Arabia](https://www.oecd.org/content/dam/oecd/en/topics/policy-issue-focus/aeoi/saudi-arabia-tin.pdf), 2018. The tax number (TIN) has ten digits, and the last one is a check digit.
- ZATCA: [E-invoicing Detailed Technical Guideline](https://zatca.gov.sa/en/E-Invoicing/Introduction/Guidelines/Documents/E-invoicing-Detailed-Technical-Guideline.pdf), November 2022. An eleventh digit of 1 marks a VAT group.
- ZATCA: [VAT taxable person lookup](https://zatca.gov.sa/en/eServices/Pages/TaxpayerLookup.aspx). Anyone can look up whether a business is registered for VAT.

## About this project

This project was built with AI tools and checked with the tests in this repository. To run them, use `python3 -m unittest discover -s tests`. The project is independent and not connected to ZATCA.

[MIT licence](LICENSE). Copyright (c) 2026 Mohamed Abdelbaky.

<div dir="rtl">

## العربية

### ما تفعله هذه الأداة

تكتشف هذه الأداة أخطاء الكتابة في الأرقام الضريبية السعودية قبل أن تصل إلى فاتورة أو قائمة موردين. وهي صفحة بالعربية والإنجليزية تعمل دون اتصال بالإنترنت، ومعها برامج صغيرة بلغات Python وJavaScript وSQL.

مثال: إذا كان الرقم في الفاتورة `300000699600003` وكتبت `310000699600003`، تجيب الأداة:

> **يحتاج إلى مراجعة.** يبدو أن في الخانات العشر الأولى من اليسار خطأً. قارنها بالفاتورة أو بشهادة ضريبة القيمة المضافة.

الخانة العاشرة من اليسار هي رقم التحقق، وتُحسب من الخانات التسع التي قبلها. طريقة الحساب التي نستخدمها ليست رسمية. لم نجد شرحًا رسميًا لها، فاستنتجناها من أرقام نشرتها الشركات.

### طريقة الاستخدام

اضغط Code في صفحة GitHub ثم Download ZIP. فك ضغط الملف وافتح `index.html` في المتصفح. اكتب الأرقام أو الصقها، رقم في كل سطر، ثم اضغط «افحص». الأرقام التي تكتبها لا تُرسل إلى أي مكان. وبعد الضغط على «انسخ النتائج» يمكنك لصقها في برنامج جداول البيانات.

للمطورين: أمثلة Python وJavaScript وSQL موجودة في [القسم الإنجليزي](#how-to-use-it). ولتظهر الأسباب بالعربية، اكتب مثلًا:<br>`python3 saudi_vat.py --lang ar 310000699600003`

### مدى موثوقية طريقة الحساب

تنطبق طريقة الحساب على 200 من أصل 202 من الأرقام الضريبية في قائمتنا، وقد جمعناها من مواقع الشركات ومن مستندات منشورة خاصة بالسوق المالية.

- تكفي أول 12 رقمًا من هذه الأرقام الـ200 للتوصل إلى طريقة الحساب، وهي تعطي بعد ذلك رقم التحقق الصحيح لكل الأرقام الباقية، وعددها 188.
- غيّرنا خانة واحدة في كل مرة، من الخانة الثانية إلى العاشرة، فكشفت طريقة الحساب كل الأخطاء، وعددها 16,200.

نعرف ثلاثة أخطاء كتابة حقيقية في مستندات منشورة، وطريقة الحساب تكشفها كلها:

1. ورد الرقم الضريبي `300275171900003` في النسخة الإنجليزية من مستند لإحدى الشركات. وفي النسخة العربية ورد هذا الرقم مرة واحدة، وورد `300278171900003` مرة واحدة أيضًا، والفرق بينهما خانة واحدة. وتذكر النسختان أيضًا الرقم المميز (TIN) للشركة، المكوّن من عشر خانات، وهو `3002781719`. وبحسب ما توصلنا إليه، يبدأ الرقم الضريبي بهذا الرقم. فخطأ الكتابة إذن في الرقم الأول، أما الثاني فصحيح وتنطبق عليه طريقة الحساب.
2. ورد الرقم المميز (TIN) لشركة أخرى في مستندها `3001534796` بجانب رقمها الضريبي `300153469600003`. وفي صفحة لاحقة ورد `3001534696`، وهو المطابق.
3. ورد الرقم المميز (TIN) لشركة ثالثة على أنه `3101032957` في صفحة، وعلى أنه `3101042957` في صفحة أخرى. والثاني هو المطابق لرقمها الضريبي `310104295700003`.

لم نبحث عن مثل هذه الأخطاء بصورة منهجية، ولذلك لا نعرف مدى انتشارها.

ويبقى رقم واحد، وهو `310572152900003`. يبدو أنه خطأ كتابة أيضًا، لكن ذلك غير مؤكد: ظهر مرة واحدة في مستند واحد، ولم نجد له مصدرًا ثانيًا، ولم تظهر أي بيانات عند البحث عنه في موقع هيئة الزكاة والضريبة والجمارك في 24 ديسمبر 2026، مع أن البحث نفسه أظهر بيانات رقم آخر نعرف أنه صحيح. تجد الرقمين اللذين لا تنطبق عليهما طريقة الحساب في [`data/misfits.csv`](data/misfits.csv).

### ما لا تكشفه هذه الأداة

- ما إذا كان الرقم مسجلًا أو ما زال ساريًا. للتأكد من ذلك، ابحث عنه في [موقع هيئة الزكاة والضريبة والجمارك](https://zatca.gov.sa/ar/eServices/Pages/TaxpayerLookup.aspx).
- ما إذا كانت الخانات من 11 إلى 14 صحيحة، لأن رقم التحقق لا يشملها.
- ما إذا تبادلت الخانتان الثالثة والثامنة مكانيهما، أو السابعة والعاشرة.
- ما إذا كان الرقم مختلقًا، لأن نحو رقم واحد من كل 12 رقمًا مختلقًا يبدو صحيحًا بالصدفة.
- ما إذا كان الرقم الذي خانته العاشرة صفر صحيحًا، لأننا لم نجد رقمًا حقيقيًا مثله. هنا قد تجيب الأداة «لا يمكن الجزم».

</div>
