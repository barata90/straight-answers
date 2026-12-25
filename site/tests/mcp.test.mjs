import assert from 'node:assert/strict';
import test from 'node:test';
import { answer, POST } from '../api/mcp.js';

const call = (name, args = {}) => answer({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name, arguments: args } }).result;
const post = (body) => POST(new Request('http://x/api/mcp', { method: 'POST', body: typeof body === 'string' ? body : JSON.stringify(body) }));

test('an assistant can say hello and list the tools', async () => {
  const hello = await (await post({ jsonrpc: '2.0', id: 1, method: 'initialize', params: { protocolVersion: '2025-06-18' } })).json();
  assert.equal(hello.result.protocolVersion, '2025-06-18');
  assert.equal((await post({ jsonrpc: '2.0', method: 'notifications/initialized' })).status, 202);
  assert.equal(answer({ jsonrpc: '2.0', id: 2, method: 'tools/list' }).result.tools.length, 5);
});
test('figures match the site', () => {
  const s = call('get_share', { market: 'UAE', wave: 12 }).structuredContent;
  assert.equal(Math.round(s.often_or_always_percent), 51);
  const c = call('compare', { a: { market: 'UAE', wave: 3 }, b: { market: 'UAE', wave: 12 } }).structuredContent;
  assert.equal(Math.round(c.b_minus_a_points), -19);
  assert.ok(c.significant && c.large_enough_to_matter);
  assert.equal(call('interviews_needed', { market: 'UAE', from_percent: 55, to_percent: 50 }).structuredContent.per_wave, 2424);
});
test('it warns and it refuses', () => {
  assert.match(call('get_share', { market: 'UAE', wave: 1 }).structuredContent.notes[0], /panel/);
  assert.ok(call('get_share', { market: 'Qatar' }).isError);
  assert.ok(call('compare', { a: { market: 'UAE', group: 'Female' }, b: { market: 'UAE', group: '18-24' } }).isError);
  assert.ok(call('compare', { a: { market: 'UAE' }, b: { market: 'UAE', wave: 11 } }).isError);
  assert.ok(call('check_interview', { market: 'UAE', answers: [1, 2] }).isError);
  assert.ok(answer({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'constructor' } }).error);
});
test('it judges an interview', () => {
  assert.deepEqual(call('check_interview', { market: 'UAE', answers: Array(20).fill(4) }).structuredContent.reasons, ['one answer to everything']);
  assert.ok(call('check_interview', { market: 'Indonesia', answers: Array.from({ length: 20 }, (_, i) => [0, 4, 1, 3, 0][i % 5]) }).structuredContent.flagged);
});
test('broken requests get an answer', async () => {
  assert.equal((await post('{')).status, 400);
  assert.equal((await post([])).status, 400);
  assert.equal((await (await post({ jsonrpc: '2.0', id: 1, method: 'nothing' })).json()).error.code, -32601);
});
