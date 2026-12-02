// Debounce and URL-state helpers.

export function debounce(fn, wait = 300) {
  let timer;
  const debounced = (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), wait);
  };
  debounced.cancel = () => clearTimeout(timer);
  return debounced;
}

// "?status=offer&page=2" -> { status: 'offer', page: '2' } for the keys we know about
export function readUrlState(search, keys) {
  const params = new URLSearchParams(search);
  const state = {};
  for (const key of keys) state[key] = params.get(key) ?? '';
  return state;
}

// Only values that differ from their default are written, so the address bar stays tidy.
export function urlFor(pathname, state, defaults = {}) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(state)) {
    if (value !== '' && value != null && String(value) !== String(defaults[key] ?? '')) {
      params.set(key, value);
    }
  }
  const text = params.toString();
  return text ? `${pathname}?${text}` : pathname;
}
