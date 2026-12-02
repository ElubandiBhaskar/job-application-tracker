// Quick checks run in the browser before anything is sent, so people get instant feedback.
// The server repeats every check; these only save a round trip.

export function validateRegistration(values) {
  const fields = {};
  if (!values.first_name.trim()) fields.first_name = 'Enter your first name.';
  if (!/^\S+@\S+\.\S+$/.test(values.email.trim())) fields.email = 'Enter a valid email address.';
  if (values.password.length < 8) fields.password = 'Use at least 8 characters.';
  if (values.password_confirm !== values.password) fields.password_confirm = 'Passwords do not match.';
  return fields;
}

export function validatePasswordChange(values) {
  const fields = {};
  if (!values.current_password) fields.current_password = 'Enter your current password.';
  if (values.new_password.length < 8) fields.new_password = 'Use at least 8 characters.';
  if (values.new_password_confirm !== values.new_password) fields.new_password_confirm = 'Passwords do not match.';
  return fields;
}

export function validateApplication(values) {
  const fields = {};
  if (!values.job_title.trim()) fields.job_title = 'Enter the job title.';
  if (!values.company_name.trim()) fields.company_name = 'Choose or type a company.';
  const low = values.salary_min === '' ? null : Number(values.salary_min);
  const high = values.salary_max === '' ? null : Number(values.salary_max);
  if (low !== null && (Number.isNaN(low) || low < 0)) fields.salary_min = 'Enter a positive number.';
  if (high !== null && (Number.isNaN(high) || high < 0)) fields.salary_max = 'Enter a positive number.';
  if (!fields.salary_min && !fields.salary_max && low !== null && high !== null && low > high) {
    fields.salary_max = "Maximum can't be lower than the minimum.";
  }
  return fields;
}

export function validateInterview(values) {
  const fields = {};
  if (!values.scheduled_at) fields.scheduled_at = 'Enter the interview date and time.';
  return fields;
}
