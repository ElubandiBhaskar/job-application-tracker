import { api, describeError } from '../lib/api.js';
import { $, clear, el, show } from '../lib/dom.js';
import { formatDate, labelFor, STATUSES, WORK_MODES } from '../lib/format.js';
import { debounce, readUrlState, urlFor } from '../lib/util.js';
import { fillSelect, renderPagination, showAlert, statusBadge } from '../lib/ui.js';

// Everything the list shows is driven by the address bar (?search=…&status=…&page=2),
// so refresh, the Back button and a copied link all give the same view.
const KEYS = ['search', 'status', 'work_mode', 'company', 'ordering', 'page'];
const DEFAULTS = { ordering: '-updated_at', page: '1' };

const rows = $('#rows');
const card = $('#table-card');
const searchBox = $('#search');
const statusSelect = $('#status-filter');
const modeSelect = $('#mode-filter');
const orderSelect = $('#ordering');
const clearButton = $('#clear-filters');
const actionError = $('#action-error');

let state = readState();
let controller = null;

function readState() {
  const s = readUrlState(window.location.search, KEYS);
  return { ...s, ordering: s.ordering || DEFAULTS.ordering, page: s.page || DEFAULTS.page };
}

function pushState(replace = false) {
  const url = urlFor(window.location.pathname, state, DEFAULTS);
  window.history[replace ? 'replaceState' : 'pushState'](null, '', url);
}

function syncControls() {
  searchBox.value = state.search;
  statusSelect.value = state.status;
  modeSelect.value = state.work_mode;
  orderSelect.value = state.ordering;
  show(clearButton, Boolean(state.search || state.status || state.work_mode || state.company));
}

const hasFilters = () => Boolean(state.search || state.status || state.work_mode || state.company);

async function load() {
  controller?.abort(); // an older, slower request must never overwrite a newer one
  controller = new AbortController();
  const mine = controller;
  card.classList.add('is-loading');
  show($('#list-error'), false);
  try {
    const data = await api.applications.list(
      { ...state, page: state.page, status: state.status },
      mine.signal,
    );
    if (mine !== controller) return;
    render(data);
  } catch (err) {
    if (err.name === 'AbortError') return;
    if (err.status === 404 && Number(state.page) > 1) {
      // the page we were on no longer exists (we deleted its last row): go back one
      state.page = String(Number(state.page) - 1);
      pushState(true);
      load();
      return;
    }
    $('[data-message]', $('#list-error')).textContent = describeError(err).message;
    show($('#list-error'), true);
    show($('#list-loading'), false);
  } finally {
    if (mine === controller) card.classList.remove('is-loading');
  }
}

function render(data) {
  show($('#list-loading'), false);
  clear(rows);
  const empty = $('#list-empty');
  const table = $('.table', card);

  if (data.count === 0) {
    clear(empty);
    if (hasFilters()) {
      empty.append(
        el('h2', { text: 'No matches' }),
        el('p', { class: 'muted', text: 'Nothing fits those filters.' }),
        el('button', { type: 'button', class: 'btn btn-primary', text: 'Clear filters', onclick: clearFilters }),
      );
    } else {
      empty.append(
        el('h2', { text: 'No applications yet' }),
        el('p', { class: 'muted', text: 'Add the first one to start tracking.' }),
        el('a', { class: 'btn btn-primary', href: '/applications/new/', text: 'Add application' }),
      );
    }
    show(empty, true);
    show(table, false);
  } else {
    show(empty, false);
    show(table, true);
  }

  for (const a of data.results) {
    rows.append(
      el(
        'tr',
        {},
        el('td', { 'data-label': 'Role' }, el('a', { class: 'row-title', href: `/applications/${a.id}/`, text: a.job_title })),
        el('td', { 'data-label': 'Company', text: a.company_name }),
        el('td', { 'data-label': 'Status' }, statusBadge(a.status)),
        el('td', { 'data-label': 'Mode', text: labelFor(WORK_MODES, a.work_mode) }),
        el('td', { 'data-label': 'Applied', text: formatDate(a.applied_date) }),
        el(
          'td',
          { class: 'row-actions' },
          el('a', { class: 'btn btn-ghost', href: `/applications/${a.id}/edit/`, text: 'Edit' }),
          el('button', { type: 'button', class: 'btn btn-ghost danger', text: 'Delete', onclick: () => remove(a) }),
        ),
      ),
    );
  }

  renderPagination($('#pagination'), data, (page) => {
    state.page = String(page);
    pushState();
    load();
    window.scrollTo({ top: 0 });
  });
}

async function remove(app) {
  showAlert(actionError, '');
  if (!window.confirm(`Delete "${app.job_title}" at ${app.company_name}? This can't be undone.`)) return;
  try {
    await api.applications.remove(app.id);
    load();
  } catch (err) {
    showAlert(actionError, describeError(err).message);
  }
}

function change(patch, { replace = false } = {}) {
  state = { ...state, ...patch, page: '1' };
  syncControls();
  pushState(replace);
  load();
}

function clearFilters() {
  state = { search: '', status: '', work_mode: '', company: '', ordering: state.ordering, page: '1' };
  syncControls();
  pushState();
  load();
}

fillSelect(statusSelect, STATUSES, { blank: 'All statuses' });
fillSelect(modeSelect, WORK_MODES, { blank: 'Any work mode' });

searchBox.addEventListener(
  'input',
  debounce(() => change({ search: searchBox.value.trim() }, { replace: true }), 300),
);
statusSelect.addEventListener('change', () => change({ status: statusSelect.value }));
modeSelect.addEventListener('change', () => change({ work_mode: modeSelect.value }));
orderSelect.addEventListener('change', () => change({ ordering: orderSelect.value }));
clearButton.addEventListener('click', clearFilters);
$('#list-retry').addEventListener('click', load);

// Back / Forward
window.addEventListener('popstate', () => {
  state = readState();
  syncControls();
  load();
});

syncControls();
load();
