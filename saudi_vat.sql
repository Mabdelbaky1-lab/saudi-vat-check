-- Catches typing mistakes in Saudi VAT numbers that are stored in a table.
--
-- The query reads the table suppliers(id, vat_number) and changes nothing. It
-- returns id, vat_number, answer and reason, one row for every supplier:
--
--   answer       reason
--   fits         matches        the check digit matches
--   cannot_tell  tenth_is_zero  we haven't seen a real number with 0 as its tenth digit
--   look_again   not_digits     it contains something other than digits
--   look_again   length         it does not have 15 digits, or it is empty or missing
--   look_again   start_end      it does not start and end with 3
--   look_again   check_digit    there seems to be a mistake in the first ten digits
--
-- To check another table, for example customers(code, tax_number), write this
-- in place of the word WITH at the start of the query:
--
--   WITH suppliers AS (SELECT code AS id, tax_number AS vat_number FROM customers),
--
-- It does less than saudi_vat.py and saudi_vat.js:
--
--   * It only removes ordinary spaces and hyphens (-).
--   * It does not read Arabic digits, or numbers stored with decimals such as
--     300000699600003.0. Both give not_digits.
--   * It does not know the sample numbers from technical documents, or numbers
--     that a spreadsheet has shortened, such as 3.00001E+14.
--
-- Tested in SQLite only. The rule for the check digit is not official.

WITH cleaned AS (
  SELECT id, vat_number,
         replace(replace(coalesce(CAST(vat_number AS TEXT), ''), ' ', ''), '-', '') AS number
  FROM suppliers
),
added_up AS (
  SELECT id, vat_number, number,
         3 * substr(number, 1, 1) + 5 * substr(number, 2, 1) + 7 * substr(number, 3, 1)
         + 13 * substr(number, 4, 1) + 17 * substr(number, 5, 1) + 19 * substr(number, 6, 1)
         + 23 * substr(number, 7, 1) + 29 * substr(number, 8, 1) + 31 * substr(number, 9, 1)
         + substr(number, 10, 1) AS total
  FROM cleaned
),
judged AS (
  SELECT id, vat_number,
         CASE
           WHEN number GLOB '*[^0-9]*' THEN 'not_digits'
           WHEN length(number) <> 15 THEN 'length'
           WHEN substr(number, 1, 1) <> '3' OR substr(number, 15, 1) <> '3' THEN 'start_end'
           WHEN substr(number, 10, 1) = '0' AND total % 11 IN (0, 1) THEN 'tenth_is_zero'
           WHEN total % 11 <> 0 THEN 'check_digit'
           ELSE 'matches'
         END AS reason
  FROM added_up
)
SELECT id, vat_number,
       CASE reason
         WHEN 'matches' THEN 'fits'
         WHEN 'tenth_is_zero' THEN 'cannot_tell'
         ELSE 'look_again'
       END AS answer,
       reason
FROM judged;
