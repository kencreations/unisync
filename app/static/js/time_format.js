/** Shared 12-hour AM/PM time formatting utility for UniSync frontend. */
export function formatTimeAmPm(value, use24h = false) {
  if (!value || typeof value !== 'string') return value || '';
  let raw = value.trim();
  if (raw.includes('T')) raw = raw.split('T')[1].slice(0, 5);
  if (!raw.includes(':')) return value;
  const [hStr, mStr] = raw.split(':');
  const h = parseInt(hStr, 10);
  const m = parseInt((mStr || '0').slice(0, 2), 10);
  if (Number.isNaN(h) || Number.isNaN(m)) return value;
  if (use24h) return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
  const ampm = h < 12 ? 'AM' : 'PM';
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${h12}:${String(m).padStart(2, '0')} ${ampm}`;
}

export function formatTimeRangeAmPm(start, end, use24h = false) {
  return `${formatTimeAmPm(start, use24h)} – ${formatTimeAmPm(end, use24h)}`;
}
