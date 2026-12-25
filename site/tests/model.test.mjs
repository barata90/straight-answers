import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { invent, judge, open } from '../public/model.js';

const read = (path) => JSON.parse(readFileSync(new URL(path, import.meta.url)));
const model = open(read('../public/data/model.json')), cases = read('model-cases.json');

test('the browser and Python agree on the surprise of an interview', () => {
  cases.grid.forEach((grid, i) => assert.ok(Math.abs(judge(model, grid, cases.market[i]).surprise - cases.surprise[i]) < 2e-3));
});

test('random clicks are odd, one answer everywhere is caught by the rule', () => {
  assert.ok(cases.grid.filter((g, i) => judge(model, g, cases.market[i]).odd).length >= 0.9 * cases.grid.length);
  const lazy = judge(model, Array(20).fill(4), 0);
  assert.ok(lazy.straight && !lazy.odd);
});

test('a sheet that the model writes itself usually passes', () => {
  let seed = 1;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const passed = Array.from({ length: 30 }, (_, i) => judge(model, invent(model, i % 3, random), i % 3)).filter((v) => !v.odd).length;
  assert.ok(passed >= 21, String(passed));
});
