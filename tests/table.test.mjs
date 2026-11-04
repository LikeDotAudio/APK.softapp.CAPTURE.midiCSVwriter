// Part of the APK.audio project — http://APK.audio — made by Anthony Kuzub
// MIT Licence. Free, for everyone, for ever. Full text in LICENSE at the root.
// THE ONE TABLE (ROAD-3494): the HUI CSV inspector registers as APKTable
// 'midi-csv-state', drawn by js/csv-table.js from the tracked hui_data.csv.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { loadApkTable, runInShim, rowsOf } = require('./apk-table-shim.cjs');
const APP = new URL('..', import.meta.url).pathname;

test('hui_data.csv draws as APKTable midi-csv-state and redraws in place', () => {
  const { window, document } = loadApkTable(APP + 'vendor/apk-table/apk-table.js');
  runInShim(window, APP + 'js/csv-table.js');
  const matrix = fs.readFileSync(APP + 'hui_data.csv', 'utf8').trim().split('\n').map((l) => l.split(','));
  const view = window.csvStateTable(document.createElement('div'));
  const t = view.show(matrix);
  assert.equal(window.APKTable.get('midi-csv-state'), t);
  assert.equal(rowsOf(t).length, matrix.length - 1);
  assert.equal(view.show(matrix.slice(0, 2)), t, 'same header: same table, new rows');
  assert.equal(rowsOf(t).length, 1);
});

test('index.html loads the vendored table and draws no <table> itself', () => {
  const html = fs.readFileSync(APP + 'index.html', 'utf8');
  assert.match(html, /vendor\/apk-table\/apk-table\.js/);
  assert.doesNotMatch(html, /<table|createElement\(['"]table/);
});
