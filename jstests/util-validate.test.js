import assert from 'node:assert/strict';
import { test } from 'node:test';

import { debounce, readUrlState, urlFor } from '../web/static/js/lib/util.js';
import {
  validateApplication, validateInterview, validatePasswordChange, validateRegistration,
} from '../web/static/js/lib/validate.js';

test('debounce waits for quiet and only fires once with the last arguments', async () => {
  const seen = [];
  const fn = debounce((v) => seen.push(v), 20);
  fn('a');
  fn('b');
  fn('c');
  assert.deepEqual(seen, []);
  await new Promise((r) => setTimeout(r, 60));
  assert.deepEqual(seen, ['c']);
});

test('debounce.cancel stops a pending call', async () => {
  const seen = [];
  const fn = debounce((v) => seen.push(v), 20);
  fn('a');
  fn.cancel();
  await new Promise((r) => setTimeout(r, 50));
  assert.deepEqual(seen, []);
});

test('readUrlState reads only known keys and defaults to empty strings', () => {
  assert.deepEqual(
    readUrlState('?status=offer&page=2&evil=1', ['search', 'status', 'page']),
    { search: '', status: 'offer', page: '2' },
  );
  assert.deepEqual(readUrlState('', ['a']), { a: '' });
});

test('urlFor leaves defaults and empty values out of the address', () => {
  const defaults = { ordering: '-updated_at', page: '1' };
  assert.equal(urlFor('/applications/', { search: '', status: '', ordering: '-updated_at', page: '1' }, defaults), '/applications/');
  assert.equal(
    urlFor('/applications/', { search: 'py dev', status: 'offer', ordering: '-applied_date', page: '2' }, defaults),
    '/applications/?search=py+dev&status=offer&ordering=-applied_date&page=2',
  );
});

test('registration checks', () => {
  const good = { first_name: 'Eva', email: 'eva@example.com', password: 'Str0ng-pass', password_confirm: 'Str0ng-pass' };
  assert.deepEqual(validateRegistration(good), {});
  const bad = validateRegistration({ first_name: ' ', email: 'nope', password: 'short', password_confirm: 'different' });
  assert.deepEqual(Object.keys(bad).sort(), ['email', 'first_name', 'password', 'password_confirm']);
});

test('password change checks', () => {
  assert.deepEqual(validatePasswordChange({ current_password: 'x', new_password: 'longenough', new_password_confirm: 'longenough' }), {});
  assert.deepEqual(
    Object.keys(validatePasswordChange({ current_password: '', new_password: 'abc', new_password_confirm: 'abd' })).sort(),
    ['current_password', 'new_password', 'new_password_confirm'],
  );
});

test('application checks, including the salary range', () => {
  const base = { job_title: 'Dev', company_name: 'Zoho', salary_min: '', salary_max: '' };
  assert.deepEqual(validateApplication(base), {});
  assert.deepEqual(Object.keys(validateApplication({ ...base, job_title: ' ', company_name: '' })).sort(), ['company_name', 'job_title']);
  assert.ok(validateApplication({ ...base, salary_min: '500', salary_max: '100' }).salary_max);
  assert.deepEqual(validateApplication({ ...base, salary_min: '100', salary_max: '100' }), {});
  assert.deepEqual(validateApplication({ ...base, salary_min: '0' }), {});
  assert.ok(validateApplication({ ...base, salary_min: '-1' }).salary_min);
  assert.ok(validateApplication({ ...base, salary_max: 'abc' }).salary_max);
});

test('interview needs a date', () => {
  assert.ok(validateInterview({ scheduled_at: '' }).scheduled_at);
  assert.deepEqual(validateInterview({ scheduled_at: '2027-01-01T10:00' }), {});
});
