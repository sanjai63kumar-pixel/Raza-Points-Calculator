import { tables } from './tables.js';
import { pointsFor, markFor, readMark, formatMark } from './scoring.js';

const byId = id => document.getElementById(id);
const controls = {
  category: byId('category'),
  event: byId('event'),
  sportClass: byId('sport-class'),
  input: byId('mark')
};
const number = new Intl.NumberFormat('en-US');
let discipline = 'field';
let mode = 'score';
let currentResult = '';
let copyTimer;
const drafts = { 'field-score': '12.50', 'track-score': '', 'field-target': '1000', 'track-target': '1000' };
const draftKey = () => discipline + '-' + mode;
const selectedDivision = () => location.hash === '#junior' ? 'Junior' : 'Senior';
const youthScoring = () => selectedDivision() === 'Junior';
const isTrack = () => discipline === 'track';
const toPoints = () => mode === 'score';

function setChoices(select, choices) {
  const old = select.value;
  select.replaceChildren(...choices.map(value => new Option(value, value)));
  if (choices.includes(old)) select.value = old;
}

function categoryRows() {
  return tables.filter(row => row.discipline === discipline && row.category === controls.category.value);
}

function refreshEvents() {
  setChoices(controls.event, [...new Set(categoryRows().map(row => row.event))]);
  refreshClasses();
}

function refreshClasses() {
  const rows = categoryRows().filter(row => row.event === controls.event.value);
  setChoices(controls.sportClass, rows.map(row => row.sportClass));
}

function currentRow() {
  return categoryRows().find(row => row.event === controls.event.value && row.sportClass === controls.sportClass.value);
}

function pressed(id, active, className) {
  byId(id).setAttribute('aria-pressed', String(active));
  byId(id).classList.toggle(className, active);
}

function syncControls() {
  pressed('score-mode', toPoints(), 'active');
  pressed('target-mode', !toPoints(), 'active');
  pressed('track', isTrack(), 'selected');
  pressed('field', !isTrack(), 'selected');
  byId('form-title').lastChild.textContent = toPoints() ? 'Performance details' : 'Target details';
  byId('mark-label').textContent = toPoints() ? (isTrack() ? 'Race time' : 'Distance') : 'Target points';
  byId('input-unit').textContent = toPoints() ? (isTrack() ? 'time' : 'm') : 'pts';
  controls.input.inputMode = toPoints() ? (isTrack() ? 'text' : 'decimal') : 'numeric';
  controls.input.placeholder = toPoints() ? (isTrack() ? 'e.g. 12.35 or 1:15.40' : 'e.g. 12.50') : 'e.g. 1000';
  byId('input-hint').textContent = toPoints()
    ? (isTrack() ? 'Enter seconds or minutes and seconds (m:ss.ss).' : 'Enter your measured throw or jump in metres.')
    : 'Enter a whole-number target from 1 to 1,199 points.';
  if (youthScoring() && !isTrack() && ['Shot Put','Javelin','Discus','Club Throw'].includes(controls.event.value)) {
    byId('input-hint').textContent += ' Junior throws use senior-weight implements.';
  }
  byId('action-label').textContent = toPoints() ? 'Calculate points' : 'Calculate target mark';
  byId('submit-icon').setAttribute('href', toPoints() ? '#calc' : '#target');
}

function resetResult() {
  const row = currentRow();
  clearTimeout(copyTimer);
  currentResult = '';
  controls.input.removeAttribute('aria-invalid');
  byId('error').textContent = '';
  byId('status').textContent = 'Awaiting entry';
  byId('score').textContent = '—';
  byId('score-unit').textContent = toPoints() ? 'pts' : '';
  byId('score-caption').textContent = toPoints() ? 'Raza points' : (isTrack() ? 'Required race time' : 'Required distance');
  byId('scale-fill').style.width = '0';
  byId('scale-marker').hidden = true;
  byId('detail-event').textContent = row.event;
  byId('detail-class').textContent = row.category + ' · ' + row.sportClass + ' · ' + selectedDivision();
  byId('detail-mark-label').textContent = toPoints() ? 'Performance' : 'Target points';
  byId('detail-mark').textContent = '—';
  byId('copy-label').textContent = 'Copy';
  byId('copy').disabled = true;
}

function switchCalculator(nextDiscipline, nextMode) {
  if (discipline === nextDiscipline && mode === nextMode) return;
  drafts[draftKey()] = controls.input.value;
  const changedDiscipline = discipline !== nextDiscipline;
  discipline = nextDiscipline;
  mode = nextMode;
  if (changedDiscipline) refreshEvents();
  controls.input.value = drafts[draftKey()];
  syncControls();
  resetResult();
}

function calculate(example = false) {
  const row = currentRow();
  const raw = controls.input.value.trim();
  resetResult();
  let points;
  let mark;
  try {
    if (toPoints()) {
      mark = readMark(raw, isTrack());
      points = pointsFor(row, mark, youthScoring());
    } else {
      points = /^\d+$/.test(raw) ? Number(raw) : NaN;
      mark = markFor(row, points, youthScoring());
    }
  } catch (error) {
    byId('error').textContent = error.message;
    controls.input.setAttribute('aria-invalid', 'true');
    byId('status').textContent = 'Check entry';
    controls.input.focus();
    return;
  }
  const formatted = formatMark(row, mark);
  const [markNumber, unit = 'min:s'] = formatted.split(' ');
  byId('status').textContent = example ? 'Example' : 'Calculated';
  byId('score').textContent = toPoints() ? number.format(points) : markNumber;
  byId('score-unit').textContent = toPoints() ? 'pts' : unit;
  byId('score-caption').textContent = toPoints() ? 'Raza points' : (isTrack() ? 'Maximum time for ' : 'Minimum distance for ') + number.format(points) + ' points';
  const scale = Math.min(100, Math.max(0, 100 * points / row.a)) + '%';
  byId('scale-fill').style.width = scale;
  byId('scale-marker').style.left = scale;
  byId('scale-marker').hidden = false;
  byId('detail-mark').textContent = toPoints() ? formatted : number.format(points) + ' pts';
  currentResult = row.category + ' · ' + row.event + ' · ' + row.sportClass + ' · ' + selectedDivision() + '\n' +
    (toPoints() ? formatted + ' = ' + number.format(points) + ' Raza points' :
      number.format(points) + ' Raza points requires ' + formatted + (isTrack() ? ' or faster' : ' or farther')) +
    '\nWorld Para Athletics 2025–2026 tables';
  byId('copy').disabled = false;
  if (!example && window.matchMedia('(max-width:720px)').matches) {
    document.querySelector('.result-card').scrollIntoView({ block:'nearest', behavior:window.matchMedia('(prefers-reduced-motion:reduce)').matches ? 'instant' : 'smooth' });
  }
}

for (const value of ['field','track']) {
  byId(value).addEventListener('click', () => switchCalculator(value, mode));
}
for (const value of ['score','target']) {
  byId(value + '-mode').addEventListener('click', () => switchCalculator(discipline, value));
}
controls.category.addEventListener('change', () => { refreshEvents(); syncControls(); resetResult(); });
controls.event.addEventListener('change', () => { refreshClasses(); syncControls(); resetResult(); });
controls.sportClass.addEventListener('change', resetResult);
controls.input.addEventListener('input', resetResult);
byId('calculator').addEventListener('submit', event => {
  event.preventDefault();
  calculate();
});
byId('copy').addEventListener('click', async () => {
  const result = currentResult;
  if (!result) return;
  try {
    await navigator.clipboard.writeText(result);
    if (result === currentResult) byId('copy-label').textContent = 'Copied';
  } catch {
    window.prompt('Copy your result', result);
  }
  clearTimeout(copyTimer);
  copyTimer = setTimeout(() => { byId('copy-label').textContent = 'Copy'; }, 2200);
});
byId('guide-open').addEventListener('click', () => byId('guide').showModal());
byId('guide-close').addEventListener('click', () => byId('guide').close());
byId('guide').addEventListener('click', event => {
  if (event.target !== byId('guide')) return;
  const box = byId('guide').getBoundingClientRect();
  if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) byId('guide').close();
});
function showDivision(useExample) {
  const junior = youthScoring();
  const title = junior ? 'Junior Raza Calculator' : 'Raza Points Calculator';
  byId('title').textContent = title;
  document.title = title + ' · RazaLab';
  byId('division-intro').textContent = junior
    ? 'Calculate junior points or find your target mark using the World Para Athletics Youth tables.'
    : 'Convert a track or field performance into points, or find the mark you need for your next target.';
  for (const division of ['Senior', 'Junior']) {
    const link = byId(division.toLowerCase() + '-link');
    if (division === selectedDivision()) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  syncControls();
  if (useExample) {
    controls.input.value = junior ? '12.13' : '12.50';
    calculate(true);
  } else {
    resetResult();
  }
}

window.addEventListener('hashchange', () => showDivision(byId('status').textContent === 'Example'));
refreshEvents();
showDivision(true);
