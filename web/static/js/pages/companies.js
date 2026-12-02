import { api, describeError } from '../lib/api.js';
import { $, clear, el, show } from '../lib/dom.js';
import { debounce } from '../lib/util.js';
import {
  clearErrors, renderPagination, setBusy, showAlert, showErrors, wireDialog,
} from '../lib/ui.js';

const rows = $('#rows');
const card = $('#table-card');
const dialog = $('#company-dialog');
const form = $('#company-form');
const actionError = $('#action-error');

const state = { search: '', page: 1 };
let editingId = null;
let controller = null;

wireDialog(dialog);

async function load() {
  controller?.abort();
  controller = new AbortController();
  const mine = controller;
  card.classList.add('is-loading');
  show($('#list-error'), false);
  try {
    const data = await api.companies.list({ search: state.search, page: state.page, ordering: 'name' }, mine.signal);
    if (mine !== controller) return;
    render(data);
  } catch (err) {
    if (err.name === 'AbortError') return;
    if (err.status === 404 && state.page > 1) {
      state.page -= 1; // the last company on this page was deleted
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
    if (state.search) {
      empty.append(el('h2', { text: 'No matches' }), el('p', { class: 'muted', text: 'Try a different search.' }));
    } else {
      empty.append(
        el('h2', { text: 'No companies yet' }),
        el('p', { class: 'muted', text: 'They are added automatically when you add an application, or add one here.' }),
      );
    }
    show(empty, true);
    show(table, false);
  } else {
    show(empty, false);
    show(table, true);
  }

  for (const c of data.results) {
    rows.append(
      el(
        'tr',
        {},
        el('td', { 'data-label': 'Company' }, el('span', { class: 'row-title', text: c.name }), c.website ? el('div', {}, el('a', { class: 'small', href: c.website, target: '_blank', rel: 'noopener noreferrer', text: c.website })) : null),
        el('td', { 'data-label': 'Industry', text: c.industry || '—' }),
        el('td', { 'data-label': 'Location', text: c.location || '—' }),
        el('td', { 'data-label': 'Applications' }, c.application_count > 0 ? el('a', { href: `/applications/?company=${c.id}`, text: String(c.application_count) }) : '0'),
        el(
          'td',
          { class: 'row-actions' },
          el('button', { type: 'button', class: 'btn btn-ghost', text: 'Edit', onclick: () => openDialog(c) }),
          el('button', { type: 'button', class: 'btn btn-ghost danger', text: 'Delete', onclick: () => remove(c) }),
        ),
      ),
    );
  }
  renderPagination($('#pagination'), data, (page) => {
    state.page = page;
    load();
  });
}

function openDialog(company = null) {
  editingId = company ? company.id : null;
  $('#company-title').textContent = company ? 'Edit company' : 'Add company';
  clearErrors(form);
  for (const name of ['name', 'industry', 'location', 'website', 'notes']) {
    form.elements[name].value = company ? company[name] : '';
  }
  dialog.showModal();
  form.elements.name.focus();
}

async function remove(company) {
  showAlert(actionError, '');
  if (!window.confirm(`Delete ${company.name}?`)) return;
  try {
    await api.companies.remove(company.id);
    load();
  } catch (err) {
    showAlert(actionError, describeError(err).message); // e.g. "still has 2 applications"
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  clearErrors(form);
  const data = Object.fromEntries(new FormData(form));
  data.name = data.name.trim();
  if (!data.name) {
    showErrors(form, { fields: { name: 'Enter the company name.' } });
    return;
  }
  setBusy(form, true);
  try {
    if (editingId) await api.companies.update(editingId, data);
    else await api.companies.create(data);
    dialog.close();
    load();
  } catch (err) {
    showErrors(form, describeError(err));
  } finally {
    setBusy(form, false);
  }
});

$('#add-company').addEventListener('click', () => openDialog());
$('#list-retry').addEventListener('click', load);
$('#search').addEventListener(
  'input',
  debounce((event) => {
    state.search = event.target.value.trim();
    state.page = 1;
    load();
  }, 300),
);

load();
