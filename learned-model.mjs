import { modelKeys, validInput } from './model.mjs';

// Pesos da regressão logística L2 exportados pelo treinamento em Python (2015–2017).
const intercept = 0.42249280637906306;
const terms = {
  age: [29.782608695652176, 13.982066927541457, 0.06389552652333197],
  sex: [0.3715415019762846, 0.4832167363466336, 0.8827057270263294],
  migration: [0.4505928853754941, 0.49755294896571567, 0.5139345429826321],
  blumberg: [0.4980237154150198, 0.49999609428398545, 0.5720386171045116],
  duration: [0.9429787282273484, 0.7606513317366117, -0.2881395716398961],
  wbc: [9.375939510907987, 0.40308820370236903, 0.5471162898321404],
};

// Intervalos observados na união do treino e do teste temporal.
export const observedRanges = Object.freeze({
  age: Object.freeze([4, 91]),
  duration: Object.freeze([1, 120]),
  wbc: Object.freeze([1250, 76270])
});

export function validLearnedInput(key, value) {
  if (!validInput(key, value)) return false;
  const range = observedRanges[key];
  return !range || (value >= range[0] && value <= range[1]);
}

export function learnedModel(inputs) {
  if (modelKeys.some(key => !validLearnedInput(key, inputs[key]))) return null;

  const transformed = {
    age: inputs.age,
    sex: Number(inputs.sex === 'M'),
    migration: Number(inputs.migration === 'yes'),
    blumberg: Number(inputs.blumberg === 'yes'),
    duration: Math.log(inputs.duration),
    wbc: Math.log(inputs.wbc)
  };
  const score = Object.entries(terms).reduce((sum, [key, [mean, scale, coefficient]]) =>
    sum + ((transformed[key] - mean) / scale) * coefficient, intercept);
  return { probability: 1 / (1 + Math.exp(-score)) };
}
