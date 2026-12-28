export interface FormattedScale {
  value: string;
  sup?: string;
  unit: string;
  compact: boolean;
}

export function formatSciMeters(meters: number): FormattedScale {
  if (meters <= 0 || !Number.isFinite(meters)) {
    return {value: '0', unit: 'm', compact: false};
  }
  const exp = Math.floor(Math.log10(meters));
  const mant = meters / Math.pow(10, exp);
  return {
    value: `${mant.toFixed(2)} × 10`,
    sup: String(exp),
    unit: 'm',
    compact: true,
  };
}

/** Format pinch gap: 0.015 m * 2^(-n) across cm -> mm -> μm -> nm -> pm -> fm -> 10^-35 m */
export function formatPinchDistance(n: number): FormattedScale {
  const meters = 0.015 * Math.pow(2, -n);
  if (meters >= 0.01) return {value: (meters * 100).toFixed(2), unit: 'cm', compact: false};
  if (meters >= 1e-3) return {value: (meters * 1000).toFixed(2), unit: 'mm', compact: false};
  if (meters >= 1e-6) return {value: (meters * 1e6).toFixed(1), unit: 'μm', compact: false};
  if (meters >= 1e-11) return {value: (meters * 1e9).toFixed(3), unit: 'nm', compact: false};
  if (meters >= 1e-13) return {value: (meters * 1e12).toFixed(2), unit: 'pm', compact: false};
  if (meters >= 1e-16) return {value: (meters * 1e15).toFixed(2), unit: 'fm', compact: false};
  return formatSciMeters(meters);
}

const METERS_PER_LIGHT_YEAR = 9.46073047258e15;

/** Format paper-fold thickness: 0.1 mm * 2^n across mm -> m -> km -> 万 km -> 亿光年 */
export function formatFoldThickness(n: number): FormattedScale {
  const meters = 0.0001 * Math.pow(2, n);
  if (meters < 0.01) return {value: (meters * 1000).toFixed(2), unit: 'mm', compact: false};
  if (meters < 1) return {value: (meters * 100).toFixed(1), unit: 'cm', compact: false};
  if (meters < 1000) return {value: meters.toFixed(1), unit: 'm', compact: false};
  const km = meters / 1000;
  if (km < 10000) return {value: km.toFixed(km < 100 ? 1 : 0), unit: 'km', compact: false};
  const wanKm = km / 10000;
  if (wanKm < 1e5) return {value: wanKm.toFixed(wanKm < 100 ? 1 : 0), unit: '万 km', compact: false};
  const ly = meters / METERS_PER_LIGHT_YEAR;
  if (ly < 1e4) return {value: ly.toFixed(ly < 10 ? 2 : 0), unit: '光年', compact: false};
  const yiLy = ly / 1e8;
  if (yiLy < 1e6) return {value: yiLy.toFixed(yiLy < 10 ? 2 : 0), unit: '亿光年', compact: false};
  return formatSciMeters(meters);
}
