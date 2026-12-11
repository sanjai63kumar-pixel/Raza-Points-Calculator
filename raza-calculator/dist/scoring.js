// Both scoring curves and their rounding directions follow the WPA workbooks.
function coefficient(row, youth) {
  if (!youth) return row.c;
  return row.discipline === 'track' ? row.c * 1.16 : row.c / 0.88;
}

export function pointsFor(row, mark, youth = false) {
  const performance = row.discipline === 'track' ? 1 / mark : mark;
  return Math.floor(row.a * Math.exp(-Math.exp(row.b - coefficient(row, youth) * performance)));
}

export function markFor(row, points, youth = false) {
  if (!Number.isInteger(points) || points < 1 || points >= row.a) {
    throw new Error('Enter a whole-number target from 1 to ' + (row.a - 1).toLocaleString('en-US') + '.');
  }
  const factor = row.b - Math.log(Math.log(row.a / points));
  if (row.discipline === 'track') return Math.floor(100 * coefficient(row, youth) / factor) / 100;
  return Math.ceil(100 * factor / coefficient(row, youth)) / 100;
}

export function readMark(text, track) {
  const raw = text.trim();
  const decimal = /^(?:\d+(?:\.\d{1,2})?|\.\d{1,2})$/;
  const clock = /^(\d+):([0-5]\d)(?:\.(\d{1,2}))?$/;
  let value;
  if (track && clock.test(raw)) {
    const [, minutes, seconds, fraction = '0'] = raw.match(clock);
    value = Number(minutes) * 60 + Number(seconds) + Number('0.' + fraction);
  } else if (decimal.test(raw)) {
    value = Number(raw);
  }
  if (!(value > 0) || !Number.isSafeInteger(Math.round(value * 100))) {
    throw new Error(track ? 'Enter a positive time in seconds or m:ss.ss, with up to two decimal places.' : 'Enter a positive distance in metres, with up to two decimal places.');
  }
  return value;
}

export function formatMark(row, mark) {
  if (row.discipline === 'field') return mark.toFixed(2) + ' m';
  const hundredths = Math.round(mark * 100);
  if (hundredths < 6000) return mark.toFixed(2) + ' s';
  const minutes = Math.floor(hundredths / 6000);
  const seconds = ((hundredths % 6000) / 100).toFixed(2).padStart(5, '0');
  return minutes + ':' + seconds;
}
