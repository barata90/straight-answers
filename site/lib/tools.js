// What an AI assistant may ask. Everything comes from grouped figures that are already published on the site.
import { readFileSync } from 'node:fs';
import { judge, open } from '../public/model.js';

const read = (name) => JSON.parse(readFileSync(new URL(`../public/data/${name}.json`, import.meta.url), 'utf8'));
const cube = read('cube'), results = read('results'), model = open(read('model'));
const MARKETS = cube.markets, SCALE = ['Not at all', 'Rarely', 'Sometimes', 'Frequently', 'Always'], MATTERS = 5;
const GROUPS = Object.fromEntries(Object.entries(cube.breaks).flatMap(([b, names]) => names.map((n) => [n, b])));
const round = (v, d = 1) => Math.round(v * 10 ** d) / 10 ** d;
const pick = (value, allowed, name) => { if (!allowed.includes(value)) throw new Error(`${name} must be one of: ${allowed.join(', ')}.`); return value; };

/** Two-sided p-value of a standard normal. Abramowitz and Stegun 7.1.26, error below 2e-7. */
function chance(z) {
  const x = Math.abs(z) / Math.SQRT2, t = 1 / (1 + 0.3275911 * x);
  return Math.min(1, t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429)))) * Math.exp(-x * x));
}

function cell({ market, question = 'q16', wave, group }) {
  pick(market, MARKETS, 'market'); pick(question, Object.keys(cube.questions), 'question');
  if (wave !== undefined && group !== undefined) throw new Error('Give a wave or a group, not both. Groups are only published for waves 10 to 12 together.');
  const all = cube.cells[`${market}|${question}`], notes = [];
  let found, when;
  if (group !== undefined) { pick(group, Object.keys(GROUPS), 'group'); found = all[GROUPS[group]][group]; when = 'waves 10 to 12'; }
  else if (wave !== undefined) { if (!Number.isInteger(wave) || wave < 1 || wave > 12) throw new Error('wave must be a whole number from 1 to 12.'); found = all.wave[wave]; when = `wave ${wave}`; }
  else { found = all.total; when = 'waves 10 to 12'; }
  if (!found) throw new Error('Fewer than 50 people in this group were asked this question, so the figure is not published.');
  const [share, error, people] = found;
  if (people < 100) notes.push(`Only ${people} interviews. Read with care.`);
  if (market === 'UAE' && wave < 3) notes.push('In the UAE the panel probably changed after wave 2. Do not compare waves 1 and 2 with later ones.');
  return { share, error, out: { market, question: cube.questions[question], when, ...(group && { group }), often_or_always_percent: round(100 * share), interval_95: [round(100 * Math.max(0, share - 1.96 * error)), round(100 * Math.min(1, share + 1.96 * error))], interviews: people, notes } };
}

const market = { type: 'string', enum: MARKETS }, question = { type: 'string', enum: Object.keys(cube.questions), description: 'q1 to q20, see list_questions. Default q16, avoided going to shops.' };
const wave = { type: 'integer', minimum: 1, maximum: 12 }, group = { type: 'string', enum: Object.keys(GROUPS) };
const side = { type: 'object', properties: { market, wave, group }, required: ['market'], additionalProperties: false };
const input = (properties, required = []) => ({ type: 'object', properties, required, additionalProperties: false });

export const tools = {
  list_questions: {
    title: 'List the questions', description: 'The twenty questions, markets, waves and groups that can be asked for.', input: input({}),
    run: () => ({ questions: cube.questions, answers: SCALE, markets: MARKETS, waves: '1 (April 2020) to 12 (September 2020)', groups: Object.keys(GROUPS), source: 'Imperial College London YouGov Covid Data Hub v1.0, own analysis of grouped data' }),
  },
  get_share: {
    title: 'Look up a share', description: 'Weighted share that does something frequently or always, with its 95% interval and the number of interviews. Without a wave or group: waves 10 to 12 together.', input: input({ market, question, wave, group }, ['market']),
    run: (a) => cell(a).out,
  },
  compare: {
    title: 'Compare two groups', description: 'Difference between two shares of the same question, tested with the weights taken into account. Says separately whether it is significant and whether it is large enough to matter (5 points).', input: input({ question, a: side, b: side }, ['a', 'b']),
    run: ({ question: q, a, b }) => {
      const one = cell({ question: q, ...a }), two = cell({ question: q, ...b });
      if (JSON.stringify(a) === JSON.stringify(b)) throw new Error('Both sides are the same group.');
      const whole = (s) => s.wave === undefined && s.group === undefined, recent = (s) => s.wave === undefined || s.wave >= 10;
      if (a.market === b.market && ((whole(a) && recent(b)) || (whole(b) && recent(a)) || (a.group !== undefined && b.wave >= 10) || (b.group !== undefined && a.wave >= 10) || (a.group && b.group && GROUPS[a.group] !== GROUPS[b.group]))) throw new Error('The two sides share respondents, so this test does not hold. Compare groups of the same kind, or two different waves.');
      const gap = two.share - one.share, error = Math.hypot(one.error, two.error), p = chance(gap / error);
      return { a: one.out, b: two.out, b_minus_a_points: round(100 * gap), interval_95: [round(100 * (gap - 1.96 * error)), round(100 * (gap + 1.96 * error))], p_value: round(p, 4), significant: p < 0.05, large_enough_to_matter: Math.abs(100 * gap) >= MATTERS, note: 'One test. When many differences are tested, some are significant by chance.' };
    },
  },
  interviews_needed: {
    title: 'Plan a sample', description: 'Interviews per wave to notice a move between two shares with 80% power and 5% error, after the design effect of the market.', input: input({ market, from_percent: { type: 'number', minimum: 1, maximum: 99 }, to_percent: { type: 'number', minimum: 1, maximum: 99 } }, ['market', 'from_percent', 'to_percent']),
    run: ({ market: m, from_percent: f, to_percent: t }) => {
      pick(m, MARKETS, 'market');
      if (![f, t].every((v) => typeof v === 'number' && v >= 1 && v <= 99) || Math.abs(f - t) < 0.5) throw new Error('Give two shares from 1 to 99 that are at least half a point apart.');
      const a = f / 100, b = t / 100, effect = results.weights[m].effect;
      return { market: m, per_wave: Math.ceil(effect * (1.959964 + 0.841621) ** 2 * (a * (1 - a) + b * (1 - b)) / (a - b) ** 2), design_effect: round(effect, 2), assumes: 'two separate samples, two-sided test' };
    },
  },
  check_interview: {
    title: 'Judge an interview', description: 'Twenty answers from 0 (not at all) to 4 (always), -1 for not applicable. The AI model says how surprising they are together. A flag is a reason to look, no proof of fraud.', input: input({ market, answers: { type: 'array', items: { type: 'integer', minimum: -1, maximum: 4 }, minItems: 20, maxItems: 20 } }, ['market', 'answers']),
    run: ({ market: m, answers }) => {
      pick(m, MARKETS, 'market');
      if (!Array.isArray(answers) || answers.length !== 20 || !answers.every((v) => Number.isInteger(v) && v >= -1 && v <= 4)) throw new Error('answers must be twenty whole numbers from -1 to 4.');
      if (answers.filter((v) => v >= 0).length < 15) throw new Error('At least fifteen answers are needed.');
      const v = judge(model, answers, MARKETS.indexOf(m));
      const odd = v.bits.map((b, q) => ({ question: cube.questions[`q${q + 1}`], answer: SCALE[answers[q]], surprise_bits: b === null ? -1 : round(b) })).sort((x, y) => y.surprise_bits - x.surprise_bits).slice(0, 3);
      return { flagged: v.straight || v.odd, reasons: [v.straight && 'one answer to everything', v.odd && 'more surprising than 95 of 100 real interviews in this market'].filter(Boolean), surprise_bits: round(v.surprise, 2), limit_bits: round(v.limit, 2), oddest_answers: odd };
    },
  },
};
