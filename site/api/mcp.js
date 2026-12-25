// A read-only Model Context Protocol server over HTTP, without a session and without dependencies.
import { tools } from '../lib/tools.js';

const VERSIONS = ['2025-11-25', '2025-06-18', '2025-03-26'];
const HEADERS = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type, Accept, Authorization, Mcp-Protocol-Version, Mcp-Session-Id', 'Cache-Control': 'no-store' };
const reply = (body, status = 200) => new Response(body === null ? null : JSON.stringify(body), { status, headers: body === null ? HEADERS : { ...HEADERS, 'Content-Type': 'application/json' } });
const fail = (id, code, message) => ({ jsonrpc: '2.0', id: id ?? null, error: { code, message } });

export function answer({ jsonrpc, id, method, params = {} }) {
  if (jsonrpc !== '2.0' || typeof method !== 'string') return fail(id, -32600, 'This is not a JSON-RPC 2.0 request.');
  if (id === undefined) return null; // a notification
  const ok = (result) => ({ jsonrpc: '2.0', id, result });
  if (method === 'initialize')
    return ok({
      protocolVersion: VERSIONS.includes(params?.protocolVersion) ? params.protocolVersion : VERSIONS[0],
      capabilities: { tools: {} },
      serverInfo: { name: 'straight-answers', version: '1.0.0' },
      instructions: 'Results of an online panel survey in the UAE, Saudi Arabia and Indonesia, April to September 2020. Quote figures only from these tools, always with the interval and the number of interviews, and repeat the notes. Do not describe them as current.',
    });
  if (method === 'ping') return ok({});
  if (method === 'tools/list')
    return ok({ tools: Object.entries(tools).map(([name, t]) => ({ name, title: t.title, description: t.description, inputSchema: t.input, annotations: { readOnlyHint: true, openWorldHint: false } })) });
  if (method === 'tools/call') {
    const tool = Object.hasOwn(tools, params?.name ?? '') ? tools[params.name] : null;
    if (!tool) return fail(id, -32602, `There is no tool named ${String(params?.name).slice(0, 60)}.`);
    try {
      const data = tool.run(params.arguments ?? {});
      return ok({ content: [{ type: 'text', text: JSON.stringify(data) }], structuredContent: data });
    } catch (error) {
      return ok({ content: [{ type: 'text', text: error.message }], isError: true });
    }
  }
  return fail(id, -32601, `${method.slice(0, 60)} is not supported.`);
}

export function OPTIONS() { return reply(null, 204); }
export function GET() { return reply({ about: 'A Model Context Protocol server. Send JSON-RPC 2.0 requests with POST.', tools: Object.keys(tools) }, 405); }
export async function POST(request) {
  let message;
  try { message = JSON.parse((await request.text()).slice(0, 20000)); } catch { return reply(fail(null, -32700, 'The body is not JSON.'), 400); }
  if (message === null || typeof message !== 'object' || Array.isArray(message)) return reply(fail(null, -32600, 'Send one JSON-RPC request at a time.'), 400);
  const result = answer(message);
  return result ? reply(result) : reply(null, 202);
}
