// NusaBI looks for DuckDB at /duckdb. The files come from the npm package, so they are not kept in the repository.
import { copyFile, mkdir } from 'node:fs/promises';
import { join } from 'node:path';

const site = join(import.meta.dirname, '..');
const from = join(site, 'node_modules', '@duckdb', 'duckdb-wasm', 'dist');
const to = join(site, 'public', 'duckdb');
await mkdir(to, { recursive: true });
for (const file of ['duckdb-eh.wasm', 'duckdb-browser-eh.worker.js']) await copyFile(join(from, file), join(to, file));
