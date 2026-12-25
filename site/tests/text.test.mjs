// Every number in the text that carries data-n is compared with the results file.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8');
const results = JSON.parse(read('../public/data/results.json'));
const FORMAT = {
  count: (v) => Math.floor(v).toLocaleString('en'), pct: (v) => `${Math.round(v)}%`, pct1: (v) => `${v.toFixed(1)}%`,
  drop: (v) => String(Math.round(-v)), rise: (v) => String(Math.round(v)), miss: (v) => `${Math.round(100 - v)}%`,
};
for (const page of ['index', 'job-ad'])
  test(`the numbers in the text of ${page} are the numbers in the data`, () => {
    const found = [...read(`../public/${page}.html`).matchAll(/data-n="([^"]+)" data-f="(\w+)">([^<]+)</g)];
    assert.ok(found.length > (page === 'index' ? 35 : 1));
    for (const [, path, format, shown] of found) {
      const value = path.split('.').reduce((o, k) => o[k], results);
      assert.equal(typeof value, 'number', path);
      assert.equal(shown, FORMAT[format](value), path);
    }
  });
