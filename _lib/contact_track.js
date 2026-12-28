// Discrete observations in the renderer's coordinate system. A run starts
// only on a visible exposure. No sound for a near miss between two frames.
const ContactTrack = (() => {
  function gap(point, a, b = a) {
    if (![point, a, b].every(p => Array.isArray(p) && [2, 3].includes(p.length)
        && p.length === point.length && p.every(Number.isFinite))) {
      throw new TypeError('expected matching finite 2D or 3D coordinates');
    }
    const axis = b.map((v, i) => v - a[i]);
    const offset = point.map((v, i) => v - a[i]);
    const dot = v => axis.reduce((sum, d, i) => sum + d * v[i], 0);
    const fraction = Math.max(0, Math.min(1, dot(offset) / (dot(axis) || 1)));
    return Math.hypot(...offset.map((v, i) => v - fraction * axis[i]));
  }

  // "leave" may exceed "enter" for jittery tracks. A gap in tracking
  // invalidates the measurement instead of being treated as a separation.
  function contacts(samples, distance, enter, leave = enter) {
    if (![enter, leave].every(Number.isFinite) || enter < 0 || leave < enter)
      throw new RangeError('invalid contact tolerance');
    let active = null, nearest = null, previous = null;
    const runs = [];
    for (const sample of samples) {
      const f = sample.f;
      if (!Number.isSafeInteger(f) || f < 0 || (previous !== null && f !== previous + 1))
        throw new RangeError('missing or unordered sample at F' + f);
      previous = f;
      const d = distance(sample);
      if (!Number.isFinite(d) || d < 0) throw new RangeError('invalid gap at F' + f);
      if (!nearest || d < nearest.gap) nearest = {frame: f, gap: d};
      if (active && d > leave) active = null;
      if (!active && d <= enter) {
        active = {frame: f, endExclusive: f + 1, ordinal: runs.length};
        runs.push(active);
      }
      if (active) active.endExclusive = f + 1;
    }
    if (!nearest) throw new RangeError('empty motion trace');
    return {runs, nearest};
  }
  return {gap, contacts};
})();
if (typeof module !== 'undefined') module.exports = ContactTrack;
