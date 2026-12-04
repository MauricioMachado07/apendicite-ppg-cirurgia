import { modelKeys, validInput } from './model.mjs';

// Pesos da regressão logística L2 exportados pelo treinamento em Python (2015–2018).
const intercept = 0.2837341551556914;
const terms = {
  "age": [
    31.754060324825986,
    15.802723075457887,
    -0.0828846701619658
  ],
  "sex": [
    0.38979118329466356,
    0.48770279548143824,
    0.32289048561186817
  ],
  "migration": [
    0.4245939675174014,
    0.4942812258878879,
    0.2720846418492351
  ],
  "blumberg": [
    0.5011600928074246,
    0.49999865418286693,
    0.3477429640505774
  ],
  "duration": [
    0.9470836810164726,
    0.7772351732635547,
    -0.1527633703925395
  ],
  "wbc": [
    9.385686148919467,
    0.4261336865637421,
    0.22027726407693307
  ]
};

// Intervalos observados na base de treino final.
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
