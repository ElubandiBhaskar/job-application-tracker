// Runs on every logged-in page: the Log out button.
import { api } from '../lib/api.js';

const button = document.getElementById('logout-btn');
if (button) {
  button.addEventListener('click', async () => {
    button.disabled = true;
    try {
      await api.auth.logout();
      window.location.assign('/login/');
    } catch (err) {
      button.disabled = false;
      window.alert(err.detail || 'Could not log out. Please try again.');
    }
  });
}
