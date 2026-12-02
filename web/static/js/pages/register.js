import { api, describeError } from '../lib/api.js';
import { $ } from '../lib/dom.js';
import { validateRegistration } from '../lib/validate.js';
import { clearErrors, readForm, setBusy, showErrors } from '../lib/ui.js';

const form = $('#register-form');

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  clearErrors(form);
  const values = readForm(form);

  const fields = validateRegistration(values);
  if (Object.keys(fields).length) {
    showErrors(form, { fields });
    return;
  }

  setBusy(form, true, 'Creating account…');
  try {
    const result = await api.auth.register({
      first_name: values.first_name.trim(),
      last_name: values.last_name.trim(),
      email: values.email.trim(),
      password: values.password,
      password_confirm: values.password_confirm,
    });
    window.location.assign(result.next || '/');
  } catch (err) {
    setBusy(form, false);
    showErrors(form, describeError(err));
  }
});

