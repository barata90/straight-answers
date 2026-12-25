import { invent, judge, open } from './model.js';

const ITEMS = ['Worn a face mask outside your home', 'Washed hands with soap and water', 'Used hand sanitiser', 'Covered your nose and mouth when sneezing or coughing', 'Avoided contact with people who may have been exposed', 'Avoided going out in general', 'Avoided going to hospital or other healthcare settings', 'Avoided taking public transport', 'Avoided working outside your home', 'Avoided letting your children go to school or university', 'Avoided having guests to your home', 'Avoided small social gatherings (not more than 2 people)', 'Avoided medium-sized social gatherings (3 to 10 people)', 'Avoided large social gatherings (more than 10 people)', 'Avoided crowded areas', 'Avoided going to shops', 'Slept in separate bedrooms at home', 'Eaten separately at home', 'Cleaned frequently touched surfaces in the home', 'Avoided touching objects in public'];
const SCALE = ['Not at all', 'Rarely', 'Sometimes', 'Frequently', 'Always'];
const MARKETS = ['UAE', 'Saudi Arabia', 'Indonesia'], COLOR = { UAE: 'var(--uae)', 'Saudi Arabia': 'var(--ksa)', Indonesia: 'var(--idn)' };
const SEGMENTS = ['Careful even at home', 'Careful outside', 'Few precautions', 'Clean hands, sees friends'];
const $ = (s) => document.querySelector(s);
const el = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild; };
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const load = (name) => fetch(`data/${name}.json`).then((r) => { if (!r.ok) throw new Error(name); return r.json(); });

/* ---------- the sheet ---------- */
const form = $('#grid');
ITEMS.forEach((words, q) => form.append(el(`<fieldset class="row" data-q="${q}"><legend>${words}</legend>${SCALE.map((s, a) => `<label><input type="radio" name="q${q}" value="${a}" aria-label="${s}"></label>`).join('')}</fieldset>`)));
// A fieldset cannot be a grid in every browser, so its children are laid out by an inner wrapper.
form.querySelectorAll('.row').forEach((row) => { const inner = document.createElement('div'); inner.className = 'cells'; inner.append(...row.childNodes); row.append(inner); });
const options = (name) => MARKETS.map((m, i) => `<label><input type="radio" name="${name}" value="${i}" ${i ? '' : 'checked'}>${m}</label>`).join('');
$('#markets').insertAdjacentHTML('beforeend', options('market'));
const market = () => Number($('#markets input:checked').value);
const answers = () => ITEMS.map((_, q) => { const c = form.querySelector(`input[name=q${q}]:checked`); return c ? Number(c.value) : -1; });
let model, filling = 0;

function strip(v) {
  const w = 460, x = (b) => 12 + Math.min(b, 4.2) / 4.2 * (w - 24), shares = model.histogram.shares[market()], top = Math.max(...shares);
  const bars = shares.map((s, i) => [x(i * .1), x((i + 1) * .1), s]);
  return `<svg viewBox="0 0 ${w} 92" role="img" aria-label="Surprise ${v.surprise.toFixed(1)} bits, limit ${v.limit.toFixed(1)}">
    ${bars.map(([a, b, h]) => `<rect x="${a}" y="${58 - 40 * h / top}" width="${Math.max(b - a - .6, .6)}" height="${40 * h / top}" fill="#c3c6ce"/>`).join('')}
    <line x1="12" x2="${w - 12}" y1="58" y2="58" class="axis"/><line x1="${x(v.limit)}" x2="${x(v.limit)}" y1="10" y2="64" stroke="var(--pen)" stroke-width="2"/><text x="${x(v.limit) + 6}" y="20" style="fill:var(--pen)">limit</text>
    <path d="M${x(v.surprise)} 60 l-7 12 h14 z" fill="var(--pencil)"/><text class="name" x="${x(v.surprise)}" y="88" text-anchor="${v.surprise > 3.4 ? 'end' : v.surprise < .5 ? 'start' : 'middle'}">you</text>
    <text x="${x(v.limit) - 8}" y="20" text-anchor="end">real people</text></svg>`;
}

function update(by) {
  const grid = answers(), left = grid.filter((a) => a < 0).length, box = $('#verdict');
  form.querySelectorAll('.worst').forEach((r) => r.classList.remove('worst'));
  if (left || !model) {
    box.className = 'verdict';
    box.innerHTML = left === 20 ? '<h3>The sheet is empty</h3><p>Mark all twenty rows, or press a button.</p>' : `<h3>${left} ${left === 1 ? 'row' : 'rows'} to go</h3><p>The model answers when the sheet is full.</p>`;
    return;
  }
  const v = judge(model, grid, market()), worst = v.bits.indexOf(Math.max(...v.bits));
  const where = `<p>Given your other answers, the oddest one is "${ITEMS[worst]}: ${SCALE[grid[worst]].toLowerCase()}".</p>`;
  const [head, text] = v.straight
    ? ['Flagged by the simplest rule', '<p>One answer everywhere. The AI model sees nothing strange, because people who really answer "always" to all of it do exist. That is why the two checks work together.</p>']
    : v.odd ? ['Flagged by the AI model', `<p>95 of 100 real people here surprise it less than you do.</p>${where}`]
      : ['You passed as a real person', by === 'ai' ? '<p>A model that has learned how answers hang together can also write them. No check of the answers alone stops this kind of bot for long.</p>' : `<p>${where.slice(3)}`];
  box.className = `verdict ${v.straight || v.odd ? 'bad' : 'good'}`;
  box.innerHTML = `<h3>${head}</h3>${text}${strip(v)}`;
  if (v.odd && !v.straight) form.querySelector(`[data-q="${worst}"]`).classList.add('worst');
}

async function fill(kind) {
  const turn = ++filling, zig = [0, 1, 2, 3, 4, 3, 2, 1], start = Math.floor(Math.random() * 8), same = Math.random() < .75 ? 4 : 2;
  const make = { same: () => ITEMS.map(() => same), random: () => ITEMS.map(() => Math.floor(Math.random() * 5)), zigzag: () => ITEMS.map((_, q) => zig[(start + q) % 8]), ai: () => invent(model, market()) };
  form.reset(); update();
  if (kind === 'clear') return;
  const grid = make[kind]();
  for (let q = 0; q < grid.length; q++) {
    if (turn !== filling) return;
    form.querySelector(`input[name=q${q}][value="${grid[q]}"]`).checked = true;
    if (!calm) await new Promise((r) => setTimeout(r, 28));
  }
  update(kind);
}
form.addEventListener('change', () => { filling++; update(); });
form.addEventListener('submit', (e) => e.preventDefault());
$('#markets').addEventListener('change', () => update());
$('#presets').addEventListener('click', (e) => { const kind = e.target.dataset.fill; if (kind && (model || kind === 'clear')) fill(kind); });
load('model').then((file) => { model = open(file); update(); }).catch(() => { $('#verdict').innerHTML = '<h3>The model did not load</h3><p>Check your connection and reload the page. The findings below do not need it.</p>'; });

/* ---------- figures ---------- */
const tip = $('#tip');
function hover(node, words) {
  const show = (x, y) => { tip.innerHTML = words(); tip.hidden = false; const b = tip.getBoundingClientRect(); tip.style.left = `${Math.max(8, Math.min(x + 14, innerWidth - b.width - 8))}px`; tip.style.top = `${y - b.height - 12 < 8 ? y + 18 : y - b.height - 12}px`; };
  node.addEventListener('pointermove', (e) => show(e.clientX, e.clientY));
  node.addEventListener('pointerleave', () => { tip.hidden = true; });
}
const line = (x1, y1, x2, y2, c = 'grid') => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" class="${c}"/>`;
const label = (x, y, words, c = '', anchor = 'start') => `<text x="${x}" y="${y}" class="${c}" text-anchor="${anchor}">${words}</text>`;
const signed = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(0)}`;
const draw = (id, w, h, body, words) => { const svg = el(`<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${words}">${body}</svg>`); $(id).replaceChildren(svg); return svg; };
const small = () => innerWidth < 620;

function track(r) {
  const w = small() ? 430 : 1080, h = small() ? 380 : 430, left = 38, right = small() ? 88 : 110, base = h - 42, x = (v) => left + (v - 1) / 11 * (w - left - right), y = (v) => base - (v - 20) / 60 * (base - 22);
  let body = [20, 30, 40, 50, 60, 70, 80].map((v) => line(left, y(v), w - right, y(v)) + label(left - 8, y(v) + 4, `${v}%`, '', 'end')).join('');
  body += [1, 3, 6, 9, 12].map((v) => label(x(v), base + 22, v === 1 ? 'Wave 1' : v, '', 'middle')).join('') + label(x(1), base + 38, 'April', '', 'middle') + label(x(3), base + 38, 'mid-May', '', 'middle') + label(x(12), base + 38, 'late Sept', '', 'middle');
  const ends = { UAE: 11, 'Saudi Arabia': -7, Indonesia: 4 };
  for (const m of MARKETS) {
    const p = r.tracking.lines[m], solid = m === 'UAE' ? p.slice(2) : p;
    body += `<path d="M${solid.map((d) => `${x(d.wave)} ${y(d.high)}`).join('L')}L${solid.slice().reverse().map((d) => `${x(d.wave)} ${y(d.low)}`).join('L')}Z" fill="${COLOR[m]}" opacity=".12"/>`;
    if (m === 'UAE') body += `<path d="M${p.slice(0, 3).map((d) => `${x(d.wave)} ${y(d.value)}`).join('L')}" fill="none" stroke="${COLOR[m]}" stroke-width="2" stroke-dasharray="3 5"/>`;
    body += `<path d="M${solid.map((d) => `${x(d.wave)} ${y(d.value)}`).join('L')}" fill="none" stroke="${COLOR[m]}" stroke-width="2.5" stroke-linejoin="round"/>`;
    body += p.map((d) => `<circle cx="${x(d.wave)}" cy="${y(d.value)}" r="4" fill="${m === 'UAE' && d.wave < 3 ? '#fff' : COLOR[m]}" stroke="${m === 'UAE' && d.wave < 3 ? COLOR[m] : '#fff'}" stroke-width="1.6"/>`).join('');
    const last = p.at(-1);
    body += label(w - right + 12, y(last.value) + ends[m], m, 'name');
  }
  body += label(x(1) + 6, y(55), small() ? 'other panel?' : 'UAE: another panel?', '', 'start') + `<line id="cross" x1="0" x2="0" y1="16" y2="${base}" class="axis" visibility="hidden"/><rect x="${left}" y="0" width="${w - left - right}" height="${base}" fill="transparent"/>`;
  const svg = draw('#c-track', w, h, body, 'Three falling lines from wave 1 to wave 12');
  let at = 1;
  const cross = svg.querySelector('#cross');
  svg.addEventListener('pointermove', (e) => { const box = svg.getBoundingClientRect(); at = Math.max(1, Math.min(12, Math.round(((e.clientX - box.left) / box.width * w - left) / (w - left - right) * 11) + 1)); cross.setAttribute('x1', x(at)); cross.setAttribute('x2', x(at)); cross.setAttribute('visibility', 'visible'); }, { capture: true });
  svg.addEventListener('pointerleave', () => cross.setAttribute('visibility', 'hidden'));
  hover(svg, () => `Wave ${at}<br>${MARKETS.map((m) => { const d = r.tracking.lines[m][at - 1]; return `${m}: <b>${d.value.toFixed(0)}%</b> (${d.low.toFixed(0)} to ${d.high.toFixed(0)})`; }).join('<br>')}`);
  $('#c-track').after(el(`<details><summary>Show as a table</summary><div class="scroll" tabindex="0" role="region" aria-label="Share by wave"><table><thead><tr><th>Wave</th>${MARKETS.map((m) => `<th>${m}</th>`).join('')}</tr></thead><tbody>${r.tracking.lines.UAE.map((d, i) => `<tr><th>${d.wave}</th>${MARKETS.map((m) => { const e = r.tracking.lines[m][i]; return `<td>${e.value.toFixed(1)}% (${e.low.toFixed(1)} to ${e.high.toFixed(1)})</td>`; }).join('')}</tr>`).join('')}</tbody></table></div></details>`));
}

function dots(id, rows, { min, max, step, width = 620, side = 110, gap = 58, words, zero = true, unit = '' }) {
  if (small()) { side = Math.min(side, 132) * (side > 150 ? 1 : .82); width = 370; }
  const h = rows.length * gap + 34, x = (v) => side + (v - min) / (max - min) * (width - side - 24);
  let body = '';
  for (let v = min; v <= max; v += small() && step === 5 ? 10 : step) body += line(x(v), 6, x(v), h - 28, zero && v === 0 ? 'axis' : 'grid') + label(x(v), h - 8, unit ? `${v}${unit}` : signed(v), '', 'middle');
  rows.forEach((r, i) => { body += label(0, i * gap + gap / 2 + 9, small() ? r.name.replace('Meeting 3 to 10 people', 'Meeting 3 to 10') : r.name, 'name') + r.draw(x, i * gap + gap / 2 + 5); });
  const svg = draw(id, width, h, body, words);
  svg.querySelectorAll('[data-tip]').forEach((n) => hover(n, () => n.dataset.tip));
}

function jump(r) {
  dots('#c-jump', MARKETS.map((m) => ({ name: m, draw: (x, y) => r.panel.jump[m].map((v, i) => `<circle cx="${x(v)}" cy="${y + ((i * 7) % 5 - 2) * 4.4}" r="6" fill="${COLOR[m]}" fill-opacity=".72" stroke="#fff" stroke-width="1.2" data-tip="${ITEMS[i]}: ${signed(v)} points"/>`).join('') })), { min: -10, max: 20, step: 5, gap: 64, words: 'In the UAE seventeen answers rise by 11 to 17 points, elsewhere they stay near zero' });
}

function house(r) {
  const w = small() ? 370 : 520, h = 150, x = (v) => 110 + v / 70 * (w - 160);
  draw('#c-house', w, h, MARKETS.map((m, i) => { const v = r.household[m].impossible, y = 8 + i * 46; return label(0, y + 21, m, 'name') + `<path d="M110 ${y}h${x(v) - 114}q4 0 4 4v22q0 4 -4 4h-${x(v) - 114}z" fill="${COLOR[m]}"/>` + label(x(v) + 9, y + 20, `${v.toFixed(0)}%`, 'value'); }).join('') + line(110, 0, 110, 142, 'axis'), 'Saudi Arabia 59%, UAE 43%, Indonesia 3%');
}

function fakes(r) {
  const heads = small() ? { rule: 'Rule', model: 'AI model', either: 'Both' } : { rule: 'Rule: one answer everywhere', model: 'AI model', either: 'Rule and model together' };
  const shade = (v) => { const t = v / 100; return `background: color-mix(in oklab, var(--pen) ${Math.round(6 + 84 * t)}%, white); color: ${t > .42 ? '#fff' : 'var(--pencil)'}`; };
  const order = ['random', 'zigzag', 'straight', 'toplines', 'copy', 'persona', 'slips'];
  $('#c-fakes').innerHTML = `<table class="catch"><thead><tr><th>Kind of fake</th>${Object.values(heads).map((t) => `<th>${t}</th>`).join('')}</tr></thead><tbody>${order.map((k) => { const f = r.fakes.kinds[k]; return `<tr><th>${f.words}</th>${Object.keys(heads).map((c) => `<td style="${shade(f[c])}">${f[c].toFixed(0)}%</td>`).join('')}</tr>`; }).join('')}</tbody></table>`;
}

function quota(r) {
  const rows = MARKETS.flatMap((m) => r.quotas[m].filter((c) => c.want - c.have >= 5).map((c) => ({ m, ...c })));
  $('#c-quota').innerHTML = `<table><thead><tr><th>Cell</th><th>Interviews</th><th>Target</th><th>Still needed</th></tr></thead><tbody>${rows.sort((a, b) => a.filled - b.filled).slice(0, 8).map((c) => `<tr><th>${c.m}, ${c.cell.replace('Female', 'women').replace('Male', 'men')}</th><td>${c.have}</td><td>${c.want}</td><td>${c.want - c.have}</td></tr>`).join('')}</tbody></table>`;
}

function women(r) {
  const rows = MARKETS.flatMap((m) => r.gaps.women[m].map((g, i) => ({ m, i, ...g })));
  const s = small(), w = s ? 370 : 560, side = s ? 158 : 250, h = 330, x = (v) => side + (v + 8) / 36 * (w - side - 14);
  let body = '';
  for (let v = -5; v <= 25; v += s ? 10 : 5) body += line(x(v), 8, x(v), h - 28, v ? 'grid' : 'axis') + label(x(v), h - 8, signed(v), '', 'middle');
  rows.forEach((g) => { const y = 24 + MARKETS.indexOf(g.m) * 100 + g.i * 27; body += (g.i ? '' : label(0, y + 4, g.m, 'name')) + label(side - 10, y + 4, (s ? ['May, June', 'July', 'Aug, Sept'] : ['May, June', 'July, early August', 'August, September'])[g.i], '', 'end') + `<g data-tip="${g.m}, ${g.period}: ${signed(g.points)} points (${g.low.toFixed(1)} to ${g.high.toFixed(1)})"><rect x="${side}" y="${y - 13}" width="${w - side}" height="26" fill="transparent"/><line x1="${x(g.low)}" x2="${x(g.high)}" y1="${y}" y2="${y}" stroke="${COLOR[g.m]}" stroke-width="2.5" stroke-linecap="round"/><circle cx="${x(g.points)}" cy="${y}" r="5.5" fill="${COLOR[g.m]}" stroke="#fff" stroke-width="1.6"/></g>`; });
  const svg = draw('#c-women', w, h, body, 'In Saudi Arabia the difference falls from 21 points to about zero');
  svg.querySelectorAll('[data-tip]').forEach((n) => hover(n, () => n.dataset.tip));
}

function drivers(r) {
  const names = r.drivers.UAE.parts.map((p) => p.name).sort((a, b) => MARKETS.reduce((s, m) => s + part(m, b) - part(m, a), 0));
  function part(m, n) { return r.drivers[m].parts.find((p) => p.name === n).share; }
  dots('#c-drivers', names.map((n) => ({ name: n, draw: (x, y) => { const v = MARKETS.map((m) => part(m, n)); return `<line x1="${x(Math.min(...v))}" x2="${x(Math.max(...v))}" y1="${y}" y2="${y}" class="axis"/>` + MARKETS.map((m, i) => `<circle cx="${x(v[i])}" cy="${y}" r="7" fill="${COLOR[m]}" stroke="#fff" stroke-width="1.6" data-tip="${m}, ${n.toLowerCase()}: ${v[i].toFixed(0)}%"/>`).join(''); } })), { min: 0, max: 45, step: 15, width: 560, side: 178, gap: 45, unit: '%', words: 'Shops carry 38% in the UAE, 42% in Saudi Arabia and 21% in Indonesia' });
  $('#c-drivers').prepend(el(`<ul class="key">${MARKETS.map((m) => `<li><i style="background:${COLOR[m]}"></i>${m}</li>`).join('')}</ul>`));
}

function segments(r) {
  const s = small(), w = s ? 430 : 1080, side = s ? 0 : 250, gap = s ? 132 : 96, h = 4 * gap + 34, x = (v) => side + 8 + v / 60 * (w - side - (s ? 46 : 60));
  let body = '';
  for (let v = 0; v <= 60; v += 10) body += line(x(v), 6, x(v), h - 28, v ? 'grid' : 'axis') + label(x(v), h - 8, `${v}%`, '', 'middle');
  r.segments.groups.forEach((g, i) => {
    const top = i * gap + (s ? 40 : 18);
    body += label(0, s ? top - 14 : top + 32, SEGMENTS[i], 'name');
    MARKETS.forEach((m, j) => { const a = g.first[m], b = g.last[m], y = top + 4 + j * 25; body += `<g data-tip="${m}: ${a.toFixed(0)}% in wave 3, ${b.toFixed(0)}% in wave 12"><rect x="${x(0)}" y="${y - 12}" width="${w - x(0)}" height="24" fill="transparent"/><line x1="${x(a)}" x2="${x(b)}" y1="${y}" y2="${y}" stroke="${COLOR[m]}" stroke-width="2.5"/><circle cx="${x(a)}" cy="${y}" r="5" fill="#fff" stroke="${COLOR[m]}" stroke-width="2.2"/><circle cx="${x(b)}" cy="${y}" r="6.5" fill="${COLOR[m]}" stroke="#fff" stroke-width="1.4"/></g>`; });
  });
  const svg = draw('#c-seg', w, h, body, 'Shares of four segments in wave 3 and wave 12');
  svg.querySelectorAll('[data-tip]').forEach((n) => hover(n, () => n.dataset.tip));
  $('#c-seg').prepend(el(`<ul class="key">${MARKETS.map((m) => `<li><i style="background:${COLOR[m]}"></i>${m}</li>`).join('')}</ul>`));
}

function calculator(r) {
  $('#calc-market').insertAdjacentHTML('beforeend', options('calc-m'));
  const run = () => {
    const m = MARKETS[$('#calc-market input:checked').value], now = $('#r-now').value / 100, move = $('#r-move').value / 100, then = now - move > .01 ? now - move : now + move;
    const effect = r.weights[m].effect, n = Math.ceil(effect * (1.959964 + .841621) ** 2 * (now * (1 - now) + then * (1 - then)) / move ** 2);
    $('#o-now').textContent = `${Math.round(now * 100)}%`; $('#o-move').textContent = `${Math.round(move * 100)} points`; $('#o-need').textContent = `${n.toLocaleString('en')} per wave`;
    $('#o-why').textContent = `80% power, 5% error, two separate samples. The weights of ${m === 'UAE' ? 'the UAE' : m} multiply the plain answer by ${effect.toFixed(2)}.`;
  };
  $('#calc').addEventListener('input', run); $('#calc').addEventListener('submit', (e) => e.preventDefault()); run();
}

load('results').then((r) => {
  const all = () => { document.querySelectorAll('#c-track + details, .key').forEach((n) => n.remove()); track(r); jump(r); house(r); women(r); drivers(r); segments(r); };
  all(); fakes(r); quota(r); calculator(r);
  let was = small();
  addEventListener('resize', () => { if (small() !== was) { was = small(); all(); } });
}).catch((e) => { console.error(e); document.querySelectorAll('[id^=c-]').forEach((n) => { n.textContent = 'This figure did not load. Reload the page to try again.'; }); });

const marks = [...document.querySelectorAll('.marks a')], places = marks.map((a) => $(a.getAttribute('href')));
const mark = () => { let now = 0; places.forEach((p, i) => { if (p.getBoundingClientRect().top < innerHeight * .4) now = i; }); marks.forEach((a, i) => (i === now ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'))); };
addEventListener('scroll', mark, { passive: true }); mark();
