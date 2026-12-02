import { api, describeError } from '../lib/api.js';
import { $, el } from '../lib/dom.js';
import { numberOrNull, STATUSES, todayLocal, WORK_MODES } from '../lib/format.js';
import { validateApplication } from '../lib/validate.js';
import { clearErrors, fillSelect, readForm, setBusy, showErrors } from '../lib/ui.js';

const page = $('#application-form-page');
const id = page.dataset.id || null; // present when editing
const form = $('#application-form');

fillSelect(form.elements.status, STATUSES, { value: 'applied' });
fillSelect(form.elements.work_mode, WORK_MODES, { value: 'onsite' });

// Suggest the companies you already have; typing a new name creates one.
async function loadCompanyOptions() {
  try {
    const data = await api.companies.list({ page_size: 100, ordering: 'name' });
    const list = $('#company-options');
    for (const c of data.results) list.append(el('option', { value: c.name }));
  } catch {
    /* suggestions are a nicety; the field still works without them */
  }
}

async function loadExisting() {
  try {
    const app = await api.applications.get(id);
    for (const name of ['job_title', 'job_url', 'location', 'source', 'applied_date', 'notes', 'status', 'work_mode']) {
      form.elements[name].value = app[name] ?? '';
    }
    form.elements.company_name.value = app.company_name;
    form.elements.salary_min.value = app.salary_min ?? '';
    form.elements.salary_max.value = app.salary_max ?? '';
    document.title = `Edit ${app.job_title} · Job Tracker`;
    form.hidden = false;
  } catch (err) {
    showErrors(form, { message: err.status === 404 ? 'That application could not be found.' : describeError(err).message });
  } finally {
    $('#form-loading').hidden = true;
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  clearErrors(form);
  const values = readForm(form);

  const fields = validateApplication(values);
  if (Object.keys(fields).length) {
    showErrors(form, { fields });
    return;
  }

  // Empty number and date boxes go out as null (an empty string isn't a number or a date).
  const payload = {
    job_title: values.job_title.trim(),
    company_name: values.company_name.trim(),
    status: values.status,
    work_mode: values.work_mode,
    applied_date: values.applied_date || null,
    location: values.location.trim(),
    source: values.source.trim(),
    job_url: values.job_url.trim(),
    salary_min: numberOrNull(values.salary_min),
    salary_max: numberOrNull(values.salary_max),
    notes: values.notes,
  };

  setBusy(form, true);
  try {
    const saved = id ? await api.applications.update(id, payload) : await api.applications.create(payload);
    window.location.assign(`/applications/${saved.id}/`);
  } catch (err) {
    setBusy(form, false);
    showErrors(form, describeError(err));
  }
});

if (id) {
  loadExisting();
} else {
  form.elements.applied_date.value = todayLocal();
}
loadCompanyOptions();
