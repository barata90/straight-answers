// The masked model of the grid, in plain JavaScript. The page and the MCP server use the same file.
const QUESTIONS = 20, ANSWERS = 5, MARKETS = 3;

function halves(base64) {
  const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
  const view = new DataView(bytes.buffer);
  return Float32Array.from({ length: bytes.length / 2 }, (_, i) => {
    const h = view.getUint16(i * 2, true), sign = h >> 15 ? -1 : 1, power = (h >> 10) & 31, part = h & 1023;
    return power === 0 ? sign * part * 2 ** -24 : sign * (1 + part / 1024) * 2 ** (power - 15);
  });
}

export function open(file) {
  const layer = Object.fromEntries(Object.entries(file.layers).map(([k, v]) => [k, halves(v.data)]));
  return { ...file, layer };
}

function dense(x, weight, bias) {
  const out = Float32Array.from(bias), width = x.length;
  for (let j = 0; j < width; j++) if (x[j] !== 0) for (let i = 0; i < out.length; i++) out[i] += weight[i * width + j] * x[j];
  return out;
}

/** Chance of each answer to every question. A hidden or skipped answer is -1. */
export function chances(model, grid, market) {
  const x = new Float32Array(QUESTIONS * (ANSWERS + 1) + MARKETS);
  grid.forEach((a, q) => { x[q * (ANSWERS + 1) + (a < 0 ? ANSWERS : a)] = 1; });
  x[QUESTIONS * (ANSWERS + 1) + market] = 1;
  const one = dense(x, model.layer['one.weight'], model.layer['one.bias']).map((v) => Math.max(v, 0));
  const two = dense(one, model.layer['two.weight'], model.layer['two.bias']).map((v, i) => one[i] + Math.max(v, 0));
  const out = dense(two, model.layer['out.weight'], model.layer['out.bias']);
  return Array.from({ length: QUESTIONS }, (_, q) => {
    const row = Array.from(out.slice(q * ANSWERS, (q + 1) * ANSWERS)), top = Math.max(...row);
    const e = row.map((v) => Math.exp(v - top)), sum = e.reduce((a, b) => a + b);
    return e.map((v) => v / sum);
  });
}

/** Hides each answer in turn and asks the model how surprised it is, in bits. */
export function judge(model, grid, market) {
  const bits = grid.map((a, q) => {
    if (a < 0) return null;
    const hidden = grid.slice();
    hidden[q] = -1;
    return -Math.log2(Math.max(chances(model, hidden, market)[q][a], 1e-9));
  });
  const asked = bits.filter((b) => b !== null), surprise = asked.reduce((a, b) => a + b, 0) / asked.length;
  const given = new Set(grid.filter((a) => a >= 0));
  return { bits, surprise, limit: model.limits[market], odd: surprise > model.limits[market], straight: given.size === 1 };
}

/** Lets the model fill in a sheet that hangs together: each answer is drawn again and again, given the others. */
export function invent(model, market, random = Math.random, sweeps = 8) {
  const grid = Array.from({ length: QUESTIONS }, () => -1);
  for (let s = 0; s < sweeps; s++)
    for (let q = 0; q < QUESTIONS; q++) {
      grid[q] = -1;
      let left = random();
      const p = chances(model, grid, market)[q];
      grid[q] = p.findIndex((v) => (left -= v) <= 0);
      if (grid[q] < 0) grid[q] = ANSWERS - 1;
    }
  return grid;
}
