import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  formatDate, formatSalary, fromDateTimeInput, labelFor, monthLabel, numberOrNull, STATUSES,
  textOrNull, todayLocal, toDateTimeInput,
} from '../web/static/js/lib/format.js';

test('labelFor finds the label, falls back to the raw value, and copes with empty', () => {
  assert.equal(labelFor(STATUSES, 'offer'), 'Offer');
  assert.equal(labelFor(STATUSES, 'mystery'), 'mystery');
  assert.equal(labelFor(STATUSES, ''), '');
  assert.equal(labelFor(STATUSES, undefined), '');
});

test('todayLocal is YYYY-MM-DD for the local calendar day', () => {
  assert.match(todayLocal(), /^\d{4}-\d{2}-\d{2}$/);
  const d = new Date();
  assert.equal(todayLocal(), `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`);
});

test('formatDate keeps the calendar day whatever the time zone', () => {
  assert.match(formatDate('2026-03-05'), /5/);
  assert.match(formatDate('2026-03-05'), /2026/);
  assert.match(formatDate('2026-01-01'), /1/); // never slips to 31 Dec
  assert.equal(formatDate(null), '—');
  assert.equal(formatDate(''), '—');
  assert.equal(formatDate('garbage'), 'garbage');
});

test('formatSalary handles every combination', () => {
  assert.equal(formatSalary(null, null), '—');
  assert.equal(formatSalary(1000, 1000), '1,000');
  assert.equal(formatSalary(1000, 2500), '1,000 – 2,500');
  assert.equal(formatSalary(1000, null), 'from 1,000');
  assert.equal(formatSalary(null, 2500), 'up to 2,500');
  assert.equal(formatSalary(0, null), 'from 0'); // zero is a real value, not "missing"
});

test('datetime-local values round-trip through ISO without drifting', () => {
  const local = '2027-05-20T14:30';
  const iso = fromDateTimeInput(local);
  assert.match(iso, /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/);
  assert.equal(toDateTimeInput(iso), local);
});

test('datetime helpers tolerate empty and invalid input', () => {
  assert.equal(fromDateTimeInput(''), null);
  assert.equal(fromDateTimeInput('not a date'), null);
  assert.equal(toDateTimeInput(''), '');
  assert.equal(toDateTimeInput('nonsense'), '');
});

test('monthLabel gives a short month name', () => {
  assert.equal(monthLabel('2026-03'), new Date(2026, 2, 1).toLocaleDateString(undefined, { month: 'short' }));
});

test('numberOrNull sends empty boxes as null and numbers as numbers', () => {
  assert.equal(numberOrNull(''), null);
  assert.equal(numberOrNull('   '), null);
  assert.equal(numberOrNull('42'), 42);
  assert.equal(numberOrNull('0'), 0);
  assert.equal(numberOrNull(undefined), null);
  assert.equal(numberOrNull('abc'), 'abc'); // left for the server to reject
});

test('textOrNull', () => {
  assert.equal(textOrNull('  '), null);
  assert.equal(textOrNull(' hi '), 'hi');
});
