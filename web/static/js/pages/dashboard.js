import { api, describeError } from '../lib/api.js';
import { $, clear, el, show } from '../lib/dom.js';
import {
  formatDate,
  formatDateTime,
  INTERVIEW_KINDS,
  labelFor,
  monthLabel,
  STATUSES,
} from '../lib/format.js';
import { statusBadge } from '../lib/ui.js';

const sections = {
  loading: $('#dash-loading'),
  error: $('#dash-error'),
  empty: $('#dash-empty'),
  content: $('#dash-content'),
};

function showOnly(name) {
  for (const [key, node] of Object.entries(sections)) show(node, key === name);
}

function statCard(label, value) {
  return el('div', { class: 'stat' }, el('span', { class: 'stat-value', text: String(value) }), el('span', { class: 'stat-label', text: label }));
}

function render(stats) {
  const grid = clear($('#dash-stats'));
  grid.append(
    statCard('Total applications', stats.total),
    statCard('Still active', stats.active),
    statCard('Upcoming interviews', stats.upcoming_interview_count),
    statCard('Offers', stats.offers),
  );

  // one bar per status, each linking to the filtered list
  const bars = clear($('#dash-status'));
  for (const { value, label } of STATUSES) {
    const n = stats.by_status[value] ?? 0;
    bars.append(
      el(
        'li',
        {},
        el('a', { class: 'bar-label', href: `/applications/?status=${value}`, text: label }),
        el('div', { class: 'bar-track', 'aria-hidden': 'true' }, el('div', { class: `bar-fill badge-${value}`, style: `width:${(n / stats.total) * 100}%` })),
        el('span', { class: 'bar-count', text: String(n) }),
      ),
    );
  }

  const maxMonth = Math.max(1, ...stats.monthly.map((m) => m.count));
  const columns = clear($('#dash-monthly'));
  for (const m of stats.monthly) {
    columns.append(
      el(
        'div',
        { class: 'column' },
        el('span', { class: 'column-count', text: String(m.count) }),
        el('div', { class: 'column-bar', style: `height:${(m.count / maxMonth) * 100}%` }),
        el('span', { class: 'column-label', text: monthLabel(m.month) }),
      ),
    );
  }

  const upcoming = clear($('#dash-upcoming'));
  if (stats.upcoming_interviews.length === 0) {
    upcoming.append(el('li', { class: 'muted', text: 'Nothing scheduled.' }));
  }
  for (const i of stats.upcoming_interviews) {
    upcoming.append(
      el(
        'li',
        {},
        el(
          'div',
          {},
          el('a', { class: 'row-title', href: `/applications/${i.application}/`, text: i.application_title }),
          el('div', { class: 'muted small', text: `${i.company_name} · ${labelFor(INTERVIEW_KINDS, i.kind)}` }),
        ),
        el('span', { class: 'muted', text: formatDateTime(i.scheduled_at) }),
      ),
    );
  }

  const recent = clear($('#dash-recent'));
  for (const a of stats.recent_applications) {
    recent.append(
      el(
        'li',
        {},
        el('a', { class: 'row-title', href: `/applications/${a.id}/`, text: a.job_title }),
        el('span', { class: 'muted', text: a.company_name }),
        statusBadge(a.status),
        el('span', { class: 'muted small', text: formatDate(a.applied_date) }),
      ),
    );
  }
}

async function load() {
  showOnly('loading');
  try {
    const stats = await api.stats.get();
    if (stats.total === 0) {
      showOnly('empty');
      return;
    }
    render(stats);
    showOnly('content');
  } catch (err) {
    $('[data-message]', sections.error).textContent = describeError(err).message;
    showOnly('error');
  }
}

$('#dash-retry').addEventListener('click', load);
load();
