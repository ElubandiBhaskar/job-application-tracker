// The one place that talks to the server. Pages call api.applications.list(...) and friends
// and never build a URL or a header themselves.
//
// Login is a normal Django session cookie, so there are no tokens to store. What every write
// request does need is Django's CSRF token, which we copy from its cookie into a header.

export class ApiError extends Error {
  constructor(status, detail, errors = {}) {
    super(detail);
    this.name = 'ApiError';
    this.status = status; // 0 means the server could not be reached
    this.detail = detail;
    this.errors = errors; // { field: ["message", ...] }
  }
}

export function getCookie(name, cookieString = globalThis.document?.cookie ?? '') {
  for (const part of cookieString.split(';')) {
    const [key, ...rest] = part.trim().split('=');
    if (key === name) return decodeURIComponent(rest.join('='));
  }
  return '';
}

// { status: ['a', 'b'], search: '', page: 2 } -> "?status=a&status=b&page=2"
export function buildQuery(params = {}) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    const values = Array.isArray(value) ? value : [value];
    for (const v of values) {
      if (v !== undefined && v !== null && v !== '') query.append(key, v);
    }
  }
  const text = query.toString();
  return text ? `?${text}` : '';
}

const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS']);

// When the session has expired the server answers 401; send the person to the login page
// and bring them back afterwards.
function sendToLogin() {
  const loc = globalThis.location;
  if (!loc || loc.pathname.startsWith('/login')) return;
  loc.assign(`/login/?next=${encodeURIComponent(loc.pathname + loc.search)}`);
}

export async function request(method, path, { body, params, signal, auth = true } = {}) {
  const headers = { Accept: 'application/json' };
  const init = { method, headers, credentials: 'same-origin', signal };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(body);
  }
  if (!SAFE_METHODS.has(method)) headers['X-CSRFToken'] = getCookie('csrftoken');

  let response;
  try {
    response = await fetch(`/api${path}${buildQuery(params)}`, init);
  } catch (err) {
    if (err?.name === 'AbortError') throw err; // a cancelled request is not an error to show
    throw new ApiError(0, "Can't reach the server. Check your connection and try again.");
  }

  let data = null;
  if (response.status !== 204) {
    try {
      data = await response.json();
    } catch {
      data = null; // an HTML error page, for example
    }
  }

  if (response.ok) return data;

  if (response.status === 401 && auth) sendToLogin();

  let detail = data?.detail;
  if (!detail) {
    detail = response.status >= 500
      ? 'The server hit a problem. Please try again in a moment.'
      : 'Request failed.';
  }
  throw new ApiError(response.status, detail, data?.errors ?? {});
}

const get = (path, params, signal) => request('GET', path, { params, signal });
const post = (path, body, options) => request('POST', path, { body, ...options });
const patch = (path, body) => request('PATCH', path, { body });
const del = (path) => request('DELETE', path);

export const api = {
  auth: {
    register: (data) => post('/auth/register/', data, { auth: false }),
    login: (data) => post('/auth/login/', data, { auth: false }),
    logout: () => post('/auth/logout/'),
    me: () => get('/auth/me/'),
    updateProfile: (data) => patch('/auth/me/', data),
    changePassword: (data) => post('/auth/change-password/', data),
  },
  applications: {
    list: (params, signal) => get('/applications/', params, signal),
    get: (id) => get(`/applications/${id}/`),
    create: (data) => post('/applications/', data),
    update: (id, data) => patch(`/applications/${id}/`, data),
    remove: (id) => del(`/applications/${id}/`),
    history: (id) => get(`/applications/${id}/history/`),
  },
  companies: {
    list: (params, signal) => get('/companies/', params, signal),
    create: (data) => post('/companies/', data),
    update: (id, data) => patch(`/companies/${id}/`, data),
    remove: (id) => del(`/companies/${id}/`),
  },
  interviews: {
    list: (params, signal) => get('/interviews/', params, signal),
    create: (data) => post('/interviews/', data),
    update: (id, data) => patch(`/interviews/${id}/`, data),
    remove: (id) => del(`/interviews/${id}/`),
  },
  stats: {
    get: () => get('/stats/'),
  },
};

// Turn whatever went wrong into { message, fields } for the forms.
export function describeError(err) {
  if (!(err instanceof ApiError)) return { message: 'Something went wrong. Please try again.', fields: {} };
  const fields = {};
  for (const [key, messages] of Object.entries(err.errors || {})) {
    if (messages && messages.length) fields[key] = messages.join(' ');
  }
  return { message: err.detail || 'Request failed.', fields };
}
