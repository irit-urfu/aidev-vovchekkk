/** Форматирование дат и чисел по-русски (как в макетах Figma). */

const MONTHS_GEN = [
  'января',
  'февраля',
  'марта',
  'апреля',
  'мая',
  'июня',
  'июля',
  'августа',
  'сентября',
  'октября',
  'ноября',
  'декабря',
];

interface Ymd {
  year: number;
  month: number; // 1..12
  day: number;
}

function parseYmd(value: string): Ymd | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
  if (match === null) {
    return null;
  }
  return { year: Number(match[1]), month: Number(match[2]), day: Number(match[3]) };
}

function pad2(value: number): string {
  return value < 10 ? `0${value}` : String(value);
}

/** Русский плюрализатор: plural(4, ['день','дня','дней']) → «дня». */
export function plural(n: number, forms: [string, string, string]): string {
  const abs = Math.abs(n) % 100;
  const last = abs % 10;
  if (abs > 10 && abs < 20) {
    return forms[2];
  }
  if (last > 1 && last < 5) {
    return forms[1];
  }
  if (last === 1) {
    return forms[0];
  }
  return forms[2];
}

/** Число дней включительно. */
export function dayCount(start: string, end: string): number {
  const a = parseYmd(start);
  const b = parseYmd(end);
  if (a === null || b === null) {
    return 0;
  }
  const ms = Date.UTC(b.year, b.month - 1, b.day) - Date.UTC(a.year, a.month - 1, a.day);
  return Math.round(ms / 86_400_000) + 1;
}

/** «4 дня» / «7 дней». */
export function daysLabel(count: number): string {
  return `${count} ${plural(count, ['день', 'дня', 'дней'])}`;
}

/** «15–18 мая 2026» или «28 апреля – 3 мая 2026». */
export function formatRange(start: string, end: string): string {
  const a = parseYmd(start);
  const b = parseYmd(end);
  if (a === null || b === null) {
    return `${start} — ${end}`;
  }
  if (a.month === b.month && a.year === b.year) {
    return `${a.day}–${b.day} ${MONTHS_GEN[b.month - 1]} ${b.year}`;
  }
  if (a.year === b.year) {
    return `${a.day} ${MONTHS_GEN[a.month - 1]} – ${b.day} ${MONTHS_GEN[b.month - 1]} ${b.year}`;
  }
  return `${a.day} ${MONTHS_GEN[a.month - 1]} ${a.year} – ${b.day} ${MONTHS_GEN[b.month - 1]} ${b.year}`;
}

/** «28.04–03.05.2026» (формат карточки приглашения, Э-8). */
export function formatRangeDotted(start: string, end: string): string {
  const a = parseYmd(start);
  const b = parseYmd(end);
  if (a === null || b === null) {
    return `${start} — ${end}`;
  }
  if (a.year === b.year) {
    return `${pad2(a.day)}.${pad2(a.month)}–${pad2(b.day)}.${pad2(b.month)}.${b.year}`;
  }
  return `${pad2(a.day)}.${pad2(a.month)}.${a.year}–${pad2(b.day)}.${pad2(b.month)}.${b.year}`;
}

/** «15 мая». */
export function formatDayShort(date: string): string {
  const d = parseYmd(date);
  if (d === null) {
    return date;
  }
  return `${d.day} ${MONTHS_GEN[d.month - 1]}`;
}

/** «16 мая» → номер дня в списке (1-based) или 0. */
export function dayNumber(days: string[], date: string): number {
  const index = days.indexOf(date);
  return index < 0 ? 0 : index + 1;
}
