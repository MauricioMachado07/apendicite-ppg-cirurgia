import { modelKeys, validInput } from './model.mjs';
import { bias, ranges, scale, threshold, trees } from './catboost-parameters.mjs';

export { ranges, threshold };

export function catboostModel(inputs) {
  if (modelKeys.some(key => {
    const value = inputs[key];
    const range = ranges[key];
    return !validInput(key, value) || (range && (value < range[0] || value > range[1]));
  })) return null;

  // CatBoost compara os preditores numéricos como float32.
  const features = [
    inputs.age, Number(inputs.sex === 'M'), Number(inputs.migration === 'yes'),
    Number(inputs.blumberg === 'yes'), Math.log(inputs.duration), Math.log(inputs.wbc)
  ].map(Math.fround);
  let sum = 0;
  for (const { splits, leaves } of trees) {
    let leaf = 0;
    splits.forEach(([feature, border], level) => {
      if (features[feature] > border) leaf |= 1 << level;
    });
    sum += leaves[leaf];
  }
  const probability = 1 / (1 + Math.exp(-(scale * sum + bias)));
  return { probability, positive: probability >= threshold };
}
