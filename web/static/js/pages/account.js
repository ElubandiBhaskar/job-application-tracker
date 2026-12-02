import { api, describeError } from '../lib/api.js';
import { $ } from '../lib/dom.js';
import { validatePasswordChange } from '../lib/validate.js';
import { clearErrors, readForm, setBusy, showAlert, showErrors } from '../lib/ui.js';

const profileForm = $('#profile-form');
const passwordForm = $('#password-form');

async function loadProfile() {
  try {
    const { user } = await api.auth.me();
    profileForm.elements.first_name.value = user.first_name;
    profileForm.elements.last_name.value = user.last_name;
  } catch (err) {
    showErrors(profileForm, describeError(err));
  }
}

profileForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  clearErrors(profileForm);
  const values = readForm(profileForm);
  if (!values.first_name.trim()) {
    showErrors(profileForm, { fields: { first_name: 'Enter your first name.' } });
    return;
  }
  setBusy(profileForm, true);
  try {
    const { user } = await api.auth.updateProfile({
      first_name: values.first_name.trim(),
      last_name: values.last_name.trim(),
    });
    $('.user-link').textContent = user.first_name; // keep the top bar in step
    showAlert(profileForm.parentElement.querySelector('[data-form-alert]'), 'Profile saved.', 'success');
  } catch (err) {
    showErrors(profileForm, describeError(err));
  } finally {
    setBusy(profileForm, false);
  }
});

passwordForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  clearErrors(passwordForm);
  const values = readForm(passwordForm);

  const fields = validatePasswordChange(values);
  if (Object.keys(fields).length) {
    showErrors(passwordForm, { fields });
    return;
  }

  setBusy(passwordForm, true);
  try {
    const result = await api.auth.changePassword(values);
    passwordForm.reset();
    showAlert(passwordForm.parentElement.querySelector('[data-form-alert]'), result.detail, 'success');
  } catch (err) {
    showErrors(passwordForm, describeError(err));
  } finally {
    setBusy(passwordForm, false);
  }
});

loadProfile();
