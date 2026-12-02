// Shared interface pieces: badges, pagination, dialogs, form feedback.
import { $, $$, clear, el, show } from './dom.js';
import { labelFor, STATUSES } from './format.js';

export function statusBadge(status) {
  return el('span', { class: `badge badge-${status}`, text: labelFor(STATUSES, status) });
}

export function fillSelect(select, items, { blank = null, value = '' } = {}) {
  clear(select);
  if (blank !== null) select.append(el('option', { value: '', text: blank }));
  for (const item of items) select.append(el('option', { value: item.value, text: item.label }));
  select.value = value;
}

// ---- page links -------------------------------------------------------------------

export function renderPagination(container, data, onPage) {
  clear(container);
  if (!data || data.total_pages <= 1) {
    show(container, false);
    return;
  }
  const first = (data.page - 1) * data.page_size + 1;
  const last = Math.min(data.page * data.page_size, data.count);
  container.append(
    el('span', { class: 'muted', text: `${first}–${last} of ${data.count}` }),
    el(
      'div',
      {},
      el('button', { type: 'button', class: 'btn btn-ghost', text: 'Previous', disabled: !data.previous, onclick: () => onPage(data.previous) }),
      el('span', { class: 'page-indicator', text: `Page ${data.page} of ${data.total_pages}` }),
      el('button', { type: 'button', class: 'btn btn-ghost', text: 'Next', disabled: !data.next, onclick: () => onPage(data.next) }),
    ),
  );
  show(container, true);
}

// ---- forms -------------------------------------------------------------------------

export function readForm(form) {
  const values = {};
  for (const control of form.elements) {
    if (control.name) values[control.name] = control.value;
  }
  return values;
}

function alertFor(form) {
  return form.parentElement.querySelector('[data-form-alert]');
}

export function showAlert(node, message, kind = 'error') {
  if (!node) return;
  node.className = `alert alert-${kind}`;
  node.textContent = message;
  node.hidden = !message;
}

export function clearErrors(form) {
  for (const node of $$('[data-error-for]', form)) {
    node.hidden = true;
    node.textContent = '';
  }
  for (const field of $$('.field.has-error', form)) field.classList.remove('has-error');
  showAlert(alertFor(form), '');
}

// fields: { name: "message" }; message: the general line shown above the form
export function showErrors(form, { message = '', fields = {} }) {
  const leftovers = [];
  for (const [name, text] of Object.entries(fields)) {
    const slot = $(`[data-error-for="${name}"]`, form);
    if (slot) {
      slot.textContent = text;
      slot.hidden = false;
      slot.closest('.field')?.classList.add('has-error');
    } else {
      leftovers.push(text);
    }
  }
  const general = [message, ...leftovers].filter(Boolean).join(' ');
  showAlert(alertFor(form), general);
  const firstBad = $('.field.has-error input, .field.has-error select, .field.has-error textarea', form);
  if (firstBad) firstBad.focus();
}

// Disable the submit button and change its label while a request is running, so a
// double click can't send the form twice.
export function setBusy(form, busy, busyText = 'Saving…') {
  const button = $('button[type="submit"]', form);
  if (!button) return;
  if (busy) {
    button.dataset.label = button.textContent;
    button.textContent = busyText;
  } else if (button.dataset.label) {
    button.textContent = button.dataset.label;
  }
  button.disabled = busy;
}

// ---- dialogs -----------------------------------------------------------------------

// <dialog> gives us focus trapping and Escape-to-close for free. We add the close buttons
// and "click the dark backdrop to close".
export function wireDialog(dialog) {
  for (const button of $$('[data-close]', dialog)) button.addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) dialog.close();
  });
}
