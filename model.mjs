import { ageLrs, durationLrs, leukocyteRanges } from './lr-table.mjs';

export const prior = 0.34;
export const historicalCutoffs = [0.31, 0.90];

function integerIn(value, min, max = Infinity) {
  return Number.isSafeInteger(value) && value >= min && value <= max;
}

function between(value, min, max) {
  return Number.isFinite(value) && value >= min && value <= max;
}

export function validInput(key, value) {
  switch (key) {
    case 'age': return integerIn(value, 1, 120);
    case 'duration': return integerIn(value, 1);
    case 'wbc': return integerIn(value, 1);
    case 'temperature': return between(value, 30, 45);
    case 'neutrophils': return between(value, 0, 100);
    case 'sex': return value === 'F' || value === 'M';
    default: return value === 'yes' || value === 'no';
  }
}

export function labLr(value) {
  if (!validInput('wbc', value) || value === 3570) return null;
  if (value < 3570) return 0.01;
  return leukocyteRanges.find(([upper]) => value <= upper)?.[1] ?? 9;
}

export function historicalBand(probability) {
  const [low, high] = historicalCutoffs;
  if (probability < low) return '< 31%';
  if (probability > high) return '> 90%';
  return '31% a 90%';
}

export const modelKeys = ['age', 'sex', 'duration', 'migration', 'blumberg', 'wbc'];
export const alvaradoKeys = [
  'migration', 'anorexia', 'nausea', 'tenderness', 'blumberg',
  'temperature', 'wbc', 'neutrophils'
];

export function appendixModel(inputs) {
  if (modelKeys.some(key => !validInput(key, inputs[key]))) return null;
  const wbcLr = labLr(inputs.wbc);
  if (wbcLr === null) return null;
  const factors = {
    age: ageLrs[inputs.age < 17 ? 0 : Math.min(inputs.age, 62) - 16],
    sex: inputs.sex === 'M' ? 4 : 0.6,
    duration: durationLrs[Math.min(inputs.duration, 19) - 1],
    migration: inputs.migration === 'yes' ? 3 : 0.4,
    blumberg: inputs.blumberg === 'yes' ? 1.8 : 0.6,
    wbc: wbcLr
  };
  const priorOdds = prior / (1 - prior);
  const combined = Object.values(factors).reduce((product, lr) => product * lr, 1);
  const odds = priorOdds * combined;
  const probability = odds / (1 + odds);
  return { factors, combined, probability, band: historicalBand(probability) };
}

const pointsIf = (test, weight = 1) => test ? weight : 0;

export function alvaradoScore(inputs) {
  if (alvaradoKeys.some(key => !validInput(key, inputs[key]))) return null;
  const points = {
    migration: pointsIf(inputs.migration === 'yes'),
    anorexia: pointsIf(inputs.anorexia === 'yes'),
    nausea: pointsIf(inputs.nausea === 'yes'),
    tenderness: pointsIf(inputs.tenderness === 'yes', 2),
    blumberg: pointsIf(inputs.blumberg === 'yes'),
    temperature: pointsIf(inputs.temperature >= 37.3),
    wbc: pointsIf(inputs.wbc >= 10000, 2),
    neutrophils: pointsIf(inputs.neutrophils >= 75)
  };
  return { points, total: Object.values(points).reduce((sum, value) => sum + value, 0) };
}
