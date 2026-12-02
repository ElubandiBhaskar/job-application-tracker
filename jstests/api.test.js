import assert from 'node:assert/strict';
import { afterEach, beforeEach, test } from 'node:test';

import { api, ApiError, buildQuery, describeError, getCookie, request } from '../web/static/js/lib/api.js';

let calls;
let nextResponse;
let assigned;

function respond(status, body) {
  nextResponse = {
    status,
    ok: status >= 200 && status < 300,
    json: async () => {
      if (body === undefined) throw new SyntaxError('no json');
      return body;
    },
  };
}

beforeEach(() => {
  calls = [];
  assigned = [];
  respond(200, {});
  globalThis.document = { cookie: 'theme=dark; csrftoken=tok%3D123; other=1' };
  globalThis.location = { pathname: '/applications/', search: '?status=offer', assign: (url) => assigned.push(url) };
  globalThis.fetch = async (url, init) => {
    calls.push({ url, init });
    if (nextResponse instanceof Error) throw nextResponse;
    return nextResponse;
  };
});

afterEach(() => {
  delete globalThis.fetch;
  delete globalThis.document;
  delete globalThis.location;
});

test('getCookie finds and decodes a cookie, or returns empty', () => {
  assert.equal(getCookie('csrftoken', 'a=1; csrftoken=tok%3D123; b=2'), 'tok=123');
  assert.equal(getCookie('missing', 'a=1'), '');
  assert.equal(getCookie('a', ''), '');
});

test('buildQuery skips empty values, repeats arrays, encodes text', () => {
  assert.equal(buildQuery({}), '');
  assert.equal(buildQuery({ search: '', page: 2, status: undefined, x: null }), '?page=2');
  assert.equal(buildQuery({ status: ['applied', 'offer'] }), '?status=applied&status=offer');
  assert.equal(buildQuery({ search: 'a b&c' }), '?search=a+b%26c');
  assert.equal(buildQuery({ page: 0 }), '?page=0'); // zero is a value
});

test('GET sends the session cookie but no CSRF header and no body', async () => {
  respond(200, { ok: true });
  const data = await request('GET', '/stats/');
  assert.deepEqual(data, { ok: true });
  const { url, init } = calls[0];
  assert.equal(url, '/api/stats/');
  assert.equal(init.credentials, 'same-origin');
  assert.equal(init.headers['X-CSRFToken'], undefined);
  assert.equal(init.body, undefined);
});

test('writes send the CSRF token and a JSON body', async () => {
  respond(201, { id: 5 });
  await api.applications.create({ job_title: 'Dev' });
  const { url, init } = calls[0];
  assert.equal(url, '/api/applications/');
  assert.equal(init.method, 'POST');
  assert.equal(init.headers['X-CSRFToken'], 'tok=123');
  assert.equal(init.headers['Content-Type'], 'application/json');
  assert.equal(init.body, '{"job_title":"Dev"}');
});

test('DELETE returns null for 204 without reading a body', async () => {
  respond(204);
  assert.equal(await api.applications.remove(7), null);
  assert.equal(calls[0].url, '/api/applications/7/');
  assert.equal(calls[0].init.method, 'DELETE');
  assert.equal(calls[0].init.headers['X-CSRFToken'], 'tok=123');
});

test('list calls turn filters into a query string', async () => {
  await api.applications.list({ search: 'py', status: '', page: 3, ordering: '-applied_date' });
  assert.equal(calls[0].url, '/api/applications/?search=py&page=3&ordering=-applied_date');
});

test('a 400 becomes an ApiError carrying the field messages', async () => {
  respond(400, { detail: 'Please fix the highlighted fields.', errors: { job_title: ['Enter the job title.'] } });
  await assert.rejects(api.applications.create({}), (err) => {
    assert.ok(err instanceof ApiError);
    assert.equal(err.status, 400);
    assert.deepEqual(err.errors, { job_title: ['Enter the job title.'] });
    return true;
  });
  assert.deepEqual(assigned, []); // no redirect for a 400
});

test('a 401 sends the person to login and remembers where they were', async () => {
  respond(401, { detail: 'Please log in to continue.' });
  await assert.rejects(api.stats.get(), (err) => err.status === 401);
  assert.deepEqual(assigned, ['/login/?next=%2Fapplications%2F%3Fstatus%3Doffer']);
});

test('a wrong password (401 on login) does not trigger the redirect', async () => {
  respond(401, { detail: 'Incorrect email or password.' });
  await assert.rejects(api.auth.login({ email: 'a', password: 'b' }), (err) => err.detail === 'Incorrect email or password.');
  assert.deepEqual(assigned, []);
});

test('no redirect loop when already on the login page', async () => {
  globalThis.location.pathname = '/login/';
  respond(401, { detail: 'x' });
  await assert.rejects(api.stats.get());
  assert.deepEqual(assigned, []);
});

test('429 keeps the server message', async () => {
  respond(429, { detail: 'Too many attempts. Please wait a minute and try again.' });
  await assert.rejects(api.auth.login({}), (err) => err.status === 429 && /Too many/.test(err.detail));
});

test('a 500 with an HTML body gives a friendly message', async () => {
  respond(500, undefined);
  await assert.rejects(api.stats.get(), (err) => err.status === 500 && /server hit a problem/.test(err.detail));
});

test('network failure becomes status 0', async () => {
  nextResponse = new TypeError('Failed to fetch');
  await assert.rejects(api.stats.get(), (err) => err.status === 0 && /Can't reach the server/.test(err.detail));
});

test('an aborted request is rethrown untouched so pages can ignore it', async () => {
  const abort = new Error('aborted');
  abort.name = 'AbortError';
  nextResponse = abort;
  await assert.rejects(api.stats.get(), (err) => err.name === 'AbortError');
});

test('describeError flattens field messages', () => {
  const err = new ApiError(400, 'Fix it', { password: ['Too short.', 'Too common.'], email: [] });
  assert.deepEqual(describeError(err), { message: 'Fix it', fields: { password: 'Too short. Too common.' } });
  assert.equal(describeError(new Error('boom')).message, 'Something went wrong. Please try again.');
});

test('every endpoint helper points at the right URL and method', async () => {
  const table = [
    [() => api.auth.me(), 'GET', '/api/auth/me/'],
    [() => api.auth.updateProfile({}), 'PATCH', '/api/auth/me/'],
    [() => api.auth.changePassword({}), 'POST', '/api/auth/change-password/'],
    [() => api.auth.logout(), 'POST', '/api/auth/logout/'],
    [() => api.applications.get(3), 'GET', '/api/applications/3/'],
    [() => api.applications.update(3, {}), 'PATCH', '/api/applications/3/'],
    [() => api.applications.history(3), 'GET', '/api/applications/3/history/'],
    [() => api.companies.create({}), 'POST', '/api/companies/'],
    [() => api.companies.update(2, {}), 'PATCH', '/api/companies/2/'],
    [() => api.companies.remove(2), 'DELETE', '/api/companies/2/'],
    [() => api.interviews.create({}), 'POST', '/api/interviews/'],
    [() => api.interviews.update(9, {}), 'PATCH', '/api/interviews/9/'],
    [() => api.interviews.remove(9), 'DELETE', '/api/interviews/9/'],
  ];
  for (const [run, method, url] of table) {
    calls.length = 0;
    respond(method === 'DELETE' ? 204 : 200, {});
    await run();
    assert.equal(calls[0].init.method, method, url);
    assert.equal(calls[0].url, url);
  }
});
