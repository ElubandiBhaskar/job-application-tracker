import { api, describeError } from '../lib/api.js';
import { $ } from '../lib/dom.js';
import { clearErrors, readForm, setBusy, showErrors } from '../lib/ui.js';

const form = $('#login-form');
const next = new URLSearchParams(window.location.search).get('next') || '';

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  clearErrors(form);
  const { email, password } = readForm(form);

  const fields = {};
  if (!email.trim()) fields.email = 'Enter your email address.';
  if (!password) fields.password = 'Enter your password.';
  if (Object.keys(fields).length) {
    showErrors(form, { fields });
    return;
  }

  setBusy(form, true, 'Logging in…');
  try {
    // the server checks `next` and only accepts addresses on this site
    const result = await api.auth.login({ email: email.trim(), password, next });
    window.location.assign(result.next || '/');
  } catch (err) {
    setBusy(form, false);
    showErrors(form, describeError(err));
  }
});
