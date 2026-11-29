// openapi.json and the app must describe the same API routes.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { makeApp } from './helpers.js';

test('every API route is in openapi.json and every operation there is a route', async () => {
  const document = JSON.parse(readFileSync(new URL('../openapi.json', import.meta.url), 'utf8'));
  const described = new Set();
  for (const [path, operations] of Object.entries(document.paths)) {
    for (const method of Object.keys(operations)) described.add(`${method.toUpperCase()} ${path}`);
  }
  const { app } = await makeApp();
  const served = new Set(app.routes.filter((route) => route.method !== 'ALL')
    .map((route) => `${route.method} ${route.path.replace(/:([a-z]+)/g, '{$1}')}`)
    .filter((route) => / \/(v1\/|config\.json|healthz)/.test(route)));
  assert.deepEqual([...served].sort(), [...described].sort());
  // Every $ref in the document points at something that exists.
  const text = JSON.stringify(document);
  for (const [, kind, name] of text.matchAll(/#\/components\/(schemas|parameters)\/([A-Za-z]+)/g)) {
    assert.ok(document.components[kind][name], `${kind}/${name}`);
  }
});

test('the migrations and brand files carried in the code are the ones in their source folders', async () => {
  const { readdirSync } = await import('node:fs');
  const { MIGRATIONS } = await import('../src/store/migrations.js');
  const folder = new URL('../migrations/', import.meta.url);
  const names = readdirSync(folder).filter((name) => name.endsWith('.sql')).sort();
  assert.deepEqual(MIGRATIONS.map((item) => item.name), names, 'run: npm run sync-migrations');
  for (const item of MIGRATIONS) assert.equal(item.sql, readFileSync(new URL(item.name, folder), 'utf8'), 'run: npm run sync-migrations');
  const brand = await import('../src/web/brand.js');
  const logo = new URL('../../branding/logo/', import.meta.url);
  for (const name of ['mark', 'lockup', 'favicon']) {
    assert.equal(brand[name], readFileSync(new URL(`${name}.svg`, logo), 'utf8').trim(), 'run: npm run sync-brand');
  }
});
