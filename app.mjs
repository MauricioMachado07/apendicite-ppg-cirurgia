import {
  appendixModel, alvaradoScore, validInput, historicalCutoffs, prior
} from './model.mjs';
import { learnedModel, observedRanges } from './learned-model.mjs';
import { catboostModel, ranges as catboostRanges, threshold as catboostThreshold } from './catboost-model.mjs';

const fields = {
  age: { label: 'Idade (anos)', type: 'number', min: 1, max: 120, placeholder: 'Ex.: 28', error: 'Informe a idade em anos inteiros, de 1 a 120.' },
  sex: {
    label: 'Sexo registrado no modelo', options: [['F', 'Feminino'], ['M', 'Masculino']],
    hint: 'Categorias disponíveis na base histórica.'
  },
  duration: { label: 'Dias com sintomas', type: 'number', min: 1, placeholder: 'Ex.: 2', hint: 'Use 1 para o primeiro dia.', error: 'Informe um número inteiro a partir de 1.' },
  migration: { label: 'Migração da dor para a FID' },
  blumberg: { label: 'Blumberg (descompressão dolorosa)' },
  wbc: { label: 'Leucócitos (células/mm³)', type: 'number', min: 1, placeholder: 'Ex.: 13200', error: 'Informe a contagem inteira, sem separador de milhar.' },
  anorexia: { label: 'Anorexia' },
  nausea: { label: 'Náusea ou vômito' },
  tenderness: { label: 'Dor à palpação da FID' },
  temperature: { label: 'Temperatura oral (°C)', type: 'number', min: 30, max: 45, step: 'any', placeholder: 'Ex.: 37,6', error: 'Informe uma temperatura entre 30 e 45 °C.' },
  neutrophils: { label: 'Neutrófilos (%)', type: 'number', min: 0, max: 100, step: 'any', placeholder: 'Ex.: 78', error: 'Informe uma porcentagem entre 0 e 100.' }
};
const yesNo = [['yes', 'Sim'], ['no', 'Não']];
const clinicalGroups = [
  ['Dados e duração', ['age', 'sex', 'duration']],
  ['Sinais e sintomas', ['migration', 'blumberg']],
  ['Hemograma inicial', ['wbc']]
];
const modes = {
  learned: {
    description: 'Preencha os achados da primeira consulta simulada.',
    resultTitle: 'Estimativa do modelo',
    resultDescription: 'Regressão logística treinada na planilha',
    groups: clinicalGroups,
    ranges: observedRanges,
    calculateOnSubmit: true,
    calculate: learnedModel,
    render: renderLearnedProbability
  },
  catboost: {
    description: 'Preencha os achados da primeira consulta simulada.',
    resultTitle: 'Estimativa do CatBoost',
    resultDescription: 'Modelo experimental em avaliação',
    groups: clinicalGroups,
    ranges: catboostRanges,
    calculateOnSubmit: true,
    calculate: catboostModel,
    render: renderLearnedProbability
  },
  model: {
    description: 'Use os achados da primeira consulta simulada.',
    resultTitle: 'Resultado do Appendix',
    resultDescription: 'Comparação pré e pós-teste',
    groups: clinicalGroups,
    calculate: appendixModel,
    render: renderProbability
  },
  alvarado: {
    description: 'Preencha os oito critérios do escore.',
    resultTitle: 'Resultado de Alvarado',
    resultDescription: 'Soma dos pontos por critério',
    groups: [
      ['Sintomas', ['migration', 'anorexia', 'nausea']],
      ['Exame físico', ['tenderness', 'blumberg', 'temperature']],
      ['Hemograma inicial', ['wbc', 'neutrophils']]
    ],
    calculate: alvaradoScore,
    render: renderScore
  }
};
const example = {
  age: '28', sex: 'M', duration: '2', migration: 'yes', blumberg: 'yes', wbc: '13200',
  anorexia: 'no', nausea: 'yes', tenderness: 'yes', temperature: '37.6', neutrophils: '78'
};
const modelLabels = {
  age: 'Idade', sex: 'Sexo registrado', duration: 'Dias com sintomas',
  migration: 'Migração da dor', blumberg: 'Blumberg', wbc: 'Leucócitos'
};
const scoreLabels = {
  migration: 'Migração da dor', anorexia: 'Anorexia', nausea: 'Náusea ou vômito',
  tenderness: 'Dor à palpação da FID', blumberg: 'Descompressão dolorosa',
  temperature: 'Temperatura ≥ 37,3 °C', wbc: 'Leucócitos ≥ 10.000/mm³',
  neutrophils: 'Neutrófilos ≥ 75%'
};

const form = document.querySelector('#case-form');
const resultPanel = document.querySelector('#result');
const announcement = document.querySelector('#announcement');
const clearButton = document.querySelector('#clear');
const estimateButton = document.querySelector('#estimate');
const resultTitle = document.querySelector('#result-title');
const numberFormatter = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 3 });
const probabilityFormatter = new Intl.NumberFormat('pt-BR', { style: 'percent', maximumFractionDigits: 2 });
const percent = value => {
  if (value > 0 && value < 0.0001) return '< 0,01%';
  if (value < 1 && value > 0.9999) return '> 99,99%';
  return probabilityFormatter.format(value);
};
let active = 'model';
let values = {};
let calculated = false;

function fieldMarkup(key) {
  const field = fields[key];
  const [min, max] = modes[active].ranges?.[key] ?? [field.min, field.max];
  const control = field.type === 'number'
    ? `<input id="${key}" type="number" min="${min}" ${max === undefined ? '' : `max="${max}"`} step="${field.step ?? 1}" inputmode="${field.step ? 'decimal' : 'numeric'}" placeholder="${field.placeholder}" autocomplete="off" required aria-describedby="${key}-hint ${key}-error">`
    : `<select id="${key}" required aria-describedby="${key}-hint ${key}-error"><option value="">Selecione</option>${(field.options ?? yesNo).map(([value, label]) => `<option value="${value}">${label}</option>`).join('')}</select>`;
  return `<div class="field"><label for="${key}">${field.label}</label>${control}
    <p class="hint" id="${key}-hint" ${key === 'migration' || field.hint ? '' : 'hidden'}>${key === 'migration' ? 'FID: fossa ilíaca direita.' : field.hint ?? ''}</p>
    <p class="error" id="${key}-error" hidden></p></div>`;
}

function renderForm() {
  const mode = modes[active];
  document.querySelector('#entry-description').textContent = mode.description;
  resultTitle.textContent = mode.resultTitle;
  document.querySelector('#result-description').textContent = mode.resultDescription;
  estimateButton.hidden = !mode.calculateOnSubmit;
  for (const key of Object.keys(modes)) {
    document.querySelector(`#${key}-tab`).setAttribute('aria-pressed', key === active);
  }
  form.innerHTML = mode.groups.map(([name, keys], index) => `
    <section class="field-group" aria-labelledby="group-${index}">
      <h3 id="group-${index}">${name}</h3>
      <div class="fields">${keys.map(fieldMarkup).join('')}</div>
    </section>`).join('');
  for (const control of form.querySelectorAll('input, select')) control.value = values[control.id] ?? '';
  refresh();
}

function getIssue(control, parsed) {
  const key = control.id;
  if (active === 'model' && key === 'wbc' && parsed === 3570) {
    return 'A tabela do projeto não define LR para 3.570 leucócitos/mm³.';
  }
  if (control.validity.badInput || (control.value !== '' && !validInput(key, parsed))) {
    return fields[key].error;
  }
  const range = modes[active].ranges?.[key];
  if (range && control.value !== '') {
    const [min, max] = range;
    if (parsed < min || parsed > max) {
      return `Informe um valor de ${numberFormatter.format(min)} a ${numberFormatter.format(max)}, intervalo observado no treino.`;
    }
  }
  return '';
}

function refresh() {
  const mode = modes[active];
  const inputs = {};
  const controls = form.querySelectorAll('input, select');
  let valid = 0;
  for (const control of controls) {
    const key = control.id;
    const value = control.type === 'number' ? control.valueAsNumber : control.value;
    const issue = getIssue(control, value);
    const error = document.querySelector(`#${key}-error`);
    error.hidden = !issue;
    error.textContent = issue;
    control.setAttribute('aria-invalid', Boolean(issue));
    if (control.type === 'select-one') control.dataset.empty = String(control.value === '');
    if (!issue && validInput(key, value)) {
      inputs[key] = value;
      valid++;
    }
  }
  const total = controls.length;
  document.querySelector('#answered-count').textContent = `${valid} de ${total}`;
  clearButton.disabled = !Object.values(values).some(Boolean) && !form.querySelector('[aria-invalid="true"]');
  estimateButton.disabled = !mode.calculateOnSubmit || valid !== total;
  const output = !mode.calculateOnSubmit || calculated ? mode.calculate(inputs) : null;
  const invalidLab = active === 'model' && form.elements.namedItem('wbc').valueAsNumber === 3570;
  resultPanel.innerHTML = mode.render(output, invalidLab, valid === total);
  const message = output
    ? active === 'alvarado'
      ? `Escore de Alvarado: ${output.total} de 10 pontos.`
      : `Probabilidade estimada pelo modelo: ${percent(output.probability)}.`
    : invalidLab ? 'Modelo sem probabilidade calculada para essa contagem de leucócitos.'
      : `${valid} de ${total} campos preenchidos.`;
  if (announcement.textContent !== message) announcement.textContent = message;
}

function renderTable(caption, labels, valuesByKey, footer = '') {
  const rows = Object.entries(valuesByKey).map(([key, value]) =>
    `<tr><th scope="row">${labels[key]}</th><td>${numberFormatter.format(value)}</td></tr>`).join('');
  return `<table class="factor-table"><caption>${caption}</caption><tbody>${rows}</tbody>${footer}</table>`;
}

function renderLearnedProbability(output, _invalidLab, complete) {
  const waiting = complete ? 'Selecione Calcular probabilidade para ver a estimativa.'
    : 'Preencha os seis campos do caso simulado.';
  return `
    <div class="metric main-metric learned-metric">
      <span class="caption">Estimativa da classe positiva</span>
      <strong>${output ? percent(output.probability) : '—'}</strong>
      <small>Estimativa do modelo para o caso simulado</small>
    </div>
    ${output ? `
      <div class="learned-scale" aria-hidden="true">
        <span style="width:${output.probability * 100}%"></span>
      </div>
      <div class="learned-axis" aria-hidden="true"><span>0%</span><span>100%</span></div>
      ${typeof output.positive === 'boolean' ? `
        <p class="standby">Classificação experimental: <strong>${output.positive ? 'positiva' : 'negativa'}</strong> · Corte do estudo: ${percent(catboostThreshold)}</p>
      ` : ''}
    ` : `<p class="standby">${waiting}</p>`}`;
}

function renderProbability(output, invalidLab) {
  const axis = [0, ...historicalCutoffs, 1].map(value =>
    `<span style="left:${value === 1 ? 'auto' : `${value * 100}%`}">${percent(value)}</span>`).join('');
  const waiting = invalidLab ? 'Estimativa indisponível para a contagem informada.'
    : 'Preencha os seis campos para calcular a estimativa.';
  return `
    <div class="metrics">
      <div class="metric"><span class="caption">Pré-teste</span><strong>${percent(prior)}</strong><small>Base histórica fixa</small></div>
      <div class="metric main-metric"><span class="caption">Pós-teste</span><strong>${output ? percent(output.probability) : '—'}</strong><small>Estimativa do modelo</small></div>
    </div>
    <div class="chart">
      <h3>Probabilidade na simulação</h3>
      <div class="plot" aria-hidden="true">
        <span class="bar" style="width:${prior * 100}%"></span>
        ${output ? `<span class="bar post" style="width:${output.probability * 100}%"></span>` : ''}
      </div>
      <div class="axis" aria-hidden="true">${axis}</div>
      <p class="subtle">${output ? `Faixa histórica <span class="band">${output.band === '< 31%' ? '&lt; 31%' : output.band}</span>. Os cortes de 31% e 90% são referências do estudo.` : 'As marcas de 31% e 90% são referências do estudo.'}</p>
    </div>
    ${output
      ? renderTable('Razões de verossimilhança (LR)', modelLabels, output.factors,
          `<tfoot><tr class="combined"><th scope="row">LR combinada</th><td>${numberFormatter.format(output.combined)}</td></tr></tfoot>`)
      : `<p class="standby">${waiting}</p>`}`;
}

function renderScore(output) {
  const segments = Array.from({ length: 10 }, (_, i) =>
    `<span${i < (output?.total ?? 0) ? ' class="earned"' : ''}></span>`).join('');
  return `
    <div class="metric main-metric"><span class="caption">Escore de Alvarado</span><strong>${output?.total ?? '—'} / 10</strong><small>Pontuação de referência</small></div>
    <div class="chart">
      <h3>Escala de 0 a 10 pontos</h3>
      <div class="score-bar" aria-hidden="true">${segments}</div>
    </div>
    ${output ? renderTable('Pontos por critério', scoreLabels, output.points)
      : '<p class="standby">Preencha os oito critérios para calcular a pontuação.</p>'}`;
}

form.addEventListener('submit', event => {
  event.preventDefault();
  if (!modes[active].calculateOnSubmit || estimateButton.disabled) return;
  calculated = true;
  refresh();
  resultTitle.focus({ preventScroll: true });
  resultTitle.scrollIntoView({ block: matchMedia('(max-width: 740px)').matches ? 'start' : 'nearest' });
});
form.addEventListener('input', event => {
  values[event.target.id] = event.target.value;
  calculated = false;
  refresh();
});
for (const key of Object.keys(modes)) {
  document.querySelector(`#${key}-tab`).addEventListener('click', () => {
    if (active === key) return;
    if (active === 'catboost' || key === 'catboost') calculated = false;
    active = key;
    renderForm();
  });
}
document.querySelector('#example').addEventListener('click', () => {
  values = { ...example };
  calculated = false;
  renderForm();
});
clearButton.addEventListener('click', () => {
  values = {};
  calculated = false;
  renderForm();
  form.elements[0].focus();
});
renderForm();
