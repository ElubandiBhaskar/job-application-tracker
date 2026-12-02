import { api, describeError } from '../lib/api.js';
import { $, clear, el, show } from '../lib/dom.js';
import {
  fromDateTimeInput, formatDate, formatDateTime, formatSalary, INTERVIEW_KINDS, INTERVIEW_STATUSES,
  labelFor, STATUSES, toDateTimeInput, WORK_MODES,
} from '../lib/format.js';
import { validateInterview } from '../lib/validate.js';
import {
  clearErrors, fillSelect, setBusy, showAlert, showErrors, statusBadge, wireDialog,
} from '../lib/ui.js';

const id = $('#detail-page').dataset.id;
const actionError = $('#action-error');
const statusSelect = $('#d-status');
const dialog = $('#interview-dialog');
const form = $('#interview-form');

let editingInterview = null;

wireDialog(dialog);
fillSelect(statusSelect, STATUSES);
fillSelect(form.elements.kind, INTERVIEW_KINDS, { value: 'technical' });
fillSelect(form.elements.status, INTERVIEW_STATUSES, { value: 'scheduled' });

function fact(label, value) {
  return [el('dt', { text: label }), el('dd', {}, value)];
}

function renderApplication(app) {
  document.title = `${app.job_title} · Job Tracker`;
  $('#d-title').textContent = app.job_title;
  $('#d-company').textContent = [app.company_name, app.location].filter(Boolean).join(' · ');
  $('#d-edit').href = `/applications/${id}/edit/`;
  clear($('#d-badge')).append(statusBadge(app.status));
  statusSelect.value = app.status;

  const facts = clear($('#d-facts'));
  facts.append(
    ...fact('Work mode', labelFor(WORK_MODES, app.work_mode)),
    ...fact('Applied', formatDate(app.applied_date)),
    ...fact('Salary', formatSalary(app.salary_min, app.salary_max)),
    ...fact('Source', app.source || '—'),
    ...fact('Posting', app.job_url ? el('a', { href: app.job_url, target: '_blank', rel: 'noopener noreferrer', text: app.job_url }) : '—'),
  );

  $('#d-notes').textContent = app.notes;
  show($('#d-notes-wrap'), Boolean(app.notes));
}

function renderHistory(entries) {
  const list = clear($('#d-history'));
  for (const h of [...entries].reverse()) {
    list.append(
      el(
        'li',
        {},
        el('span', {}, h.from_status ? [statusBadge(h.from_status), ' → ', statusBadge(h.to_status)] : ['Added as ', statusBadge(h.to_status)]),
        el('span', { class: 'muted small', text: formatDateTime(h.changed_at) }),
      ),
    );
  }
}

function renderInterviews(items) {
  const list = clear($('#d-interviews'));
  show($('#d-no-interviews'), items.length === 0);
  for (const i of items) {
    const details = [i.interviewer && `with ${i.interviewer}`, i.location].filter(Boolean).join(' · ');
    list.append(
      el(
        'li',
        {},
        el(
          'div',
          {},
          el('strong', { text: labelFor(INTERVIEW_KINDS, i.kind) }),
          ' ',
          el('span', { class: `pill pill-${i.status}`, text: labelFor(INTERVIEW_STATUSES, i.status) }),
          el('div', { class: 'muted small', text: formatDateTime(i.scheduled_at) }),
          details ? el('div', { class: 'muted small', text: details }) : null,
          i.notes ? el('div', { class: 'notes small', text: i.notes }) : null,
        ),
        el(
          'div',
          { class: 'row-actions' },
          el('button', { type: 'button', class: 'btn btn-ghost', text: 'Edit', onclick: () => openDialog(i) }),
          el('button', { type: 'button', class: 'btn btn-ghost danger', text: 'Delete', onclick: () => removeInterview(i) }),
        ),
      ),
    );
  }
}

async function load() {
  try {
    const [app, history, interviews] = await Promise.all([
      api.applications.get(id),
      api.applications.history(id),
      api.interviews.list({ application: id, page_size: 100, ordering: 'scheduled_at' }),
    ]);
    renderApplication(app);
    renderHistory(history.results);
    renderInterviews(interviews.results);
    show($('#detail-loading'), false);
    show($('#detail-error'), false);
    show($('#detail-content'), true);
  } catch (err) {
    show($('#detail-loading'), false);
    show($('#detail-content'), false);
    $('[data-message]', $('#detail-error')).textContent =
      err.status === 404 ? 'That application could not be found.' : describeError(err).message;
    show($('#detail-error'), true);
  }
}

statusSelect.addEventListener('change', async () => {
  const wanted = statusSelect.value;
  showAlert(actionError, '');
  statusSelect.disabled = true;
  try {
    await api.applications.update(id, { status: wanted });
    await load(); // reload so the timeline and applied date are right
  } catch (err) {
    showAlert(actionError, describeError(err).message);
    await load(); // put the dropdown back to what the server has
  } finally {
    statusSelect.disabled = false;
  }
});

$('#d-delete').addEventListener('click', async () => {
  showAlert(actionError, '');
  if (!window.confirm('Delete this application and its interviews? This can\'t be undone.')) return;
  try {
    await api.applications.remove(id);
    window.location.assign('/applications/');
  } catch (err) {
    showAlert(actionError, describeError(err).message);
  }
});

// ---- interviews ---------------------------------------------------------------------

function openDialog(interview = null) {
  editingInterview = interview;
  $('#interview-title').textContent = interview ? 'Edit interview' : 'Add interview';
  clearErrors(form);
  form.elements.kind.value = interview ? interview.kind : 'technical';
  form.elements.status.value = interview ? interview.status : 'scheduled';
  form.elements.scheduled_at.value = interview ? toDateTimeInput(interview.scheduled_at) : '';
  form.elements.interviewer.value = interview?.interviewer ?? '';
  form.elements.location.value = interview?.location ?? '';
  form.elements.notes.value = interview?.notes ?? '';
  dialog.showModal();
}

async function removeInterview(interview) {
  showAlert(actionError, '');
  if (!window.confirm('Delete this interview?')) return;
  try {
    await api.interviews.remove(interview.id);
    await load();
  } catch (err) {
    showAlert(actionError, describeError(err).message);
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  clearErrors(form);
  const values = Object.fromEntries(new FormData(form));

  const fields = validateInterview(values);
  if (Object.keys(fields).length) {
    showErrors(form, { fields });
    return;
  }

  const payload = {
    kind: values.kind,
    status: values.status,
    scheduled_at: fromDateTimeInput(values.scheduled_at),
    interviewer: values.interviewer.trim(),
    location: values.location.trim(),
    notes: values.notes,
  };
  setBusy(form, true);
  try {
    if (editingInterview) await api.interviews.update(editingInterview.id, payload);
    else await api.interviews.create({ ...payload, application: Number(id) });
    dialog.close();
    await load();
  } catch (err) {
    showErrors(form, describeError(err));
  } finally {
    setBusy(form, false);
  }
});

$('#add-interview').addEventListener('click', () => openDialog());

load();
