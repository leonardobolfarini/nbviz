const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, '../src/pages/analises/yearData.ts'), 'utf8');
const compiled = ts.transpile(source, { module: ts.ModuleKind.CommonJS });
const moduleObject = { exports: {} };
vm.runInNewContext(compiled, { exports: moduleObject.exports, module: moduleObject });
const { recentYears } = moduleObject.exports;

const input = ['2021', '1999', '2025', '2020', '2019', '2018', '2024', '2017', '2023', '2022', '2016', '2026', 'unknown', '20x7', ''].map((label, count) => ({ label, count }));
const result = recentYears(input);
assert.deepEqual(Array.from(result, (row) => row.name), ['2017', '2018', '2019', '2020', '2021', '2022', '2023', '2024', '2025', '2026']);
assert.equal(result.find((row) => row.name === '2025').count, 2);
assert.deepEqual(Array.from(recentYears([{label: 'erro', count: 2}])), []);
console.log('Ordenação de anos: testes passaram.');
