// Lint pro scripty vytažené z index.html / beta/index.html (tests/lint.py).
// Hlídá pasti z CLAUDE.md: kolize jmen (no-redeclare), lokální H, nedefinované proměnné.
import globals from 'globals';

const H_RULES = [
  { selector: "VariableDeclarator[id.name='H']", message: 'H je globální výška terénu H(x,z), nepoužívej ji jako lokální proměnnou.' },
  { selector: ":function > Identifier.params[name='H']", message: 'H je globální výška terénu H(x,z), nepoužívej ji jako parametr.' },
  { selector: "CatchClause > Identifier.param[name='H']", message: 'H je globální výška terénu H(x,z).' },
];

const common = {
  rules: {
    'no-undef': 'error',
    'no-redeclare': ['error', { builtinGlobals: false }],
    'no-dupe-keys': 'error',
    'no-dupe-args': 'error',
    'no-unreachable': 'error',
    'no-self-assign': 'error',
    'no-const-assign': 'error',
    'no-func-assign': 'error',
    'no-cond-assign': ['error', 'except-parens'],
    'use-isnan': 'error',
    'valid-typeof': 'error',
    'no-eval': 'error',
    'no-implied-eval': 'error',
    'no-new-func': 'error',
    'no-restricted-syntax': ['error', ...H_RULES],
  },
};

// THREE je globál jen v klasických scriptech (r128 z CDN); moduly ho importují.
// *.core.js = jádro bety (beta/js/*.js spojené v pořadí zavaděče, tests/lint.py): klasický script ve sdíleném globálním rozsahu,
// builtinGlobals hlídá kolize top-level jmen s vlastnostmi window (var name/status/top… by je přepsal).
export default [
  { files: ['**/*.core.js'], languageOptions: { ecmaVersion: 2022, sourceType: 'script', globals: { ...globals.browser } },
    rules: { ...common.rules, 'no-redeclare': ['error', { builtinGlobals: true }] } },
  { files: ['**/*.script.js'], languageOptions: { ecmaVersion: 2022, sourceType: 'script', globals: { ...globals.browser, THREE: 'readonly' } }, rules: common.rules },
  { files: ['**/*.module.js'], languageOptions: { ecmaVersion: 2022, sourceType: 'module', globals: { ...globals.browser } }, rules: common.rules },
];
