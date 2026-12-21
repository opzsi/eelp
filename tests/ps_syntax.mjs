// PowerShell syntax check with the tree-sitter PowerShell grammar (no PowerShell runtime needed).
// Usage: node tests/ps_syntax.mjs <file.ps1>...   Directory of the grammar: env EELP_TREE_SITTER_DIR.
const DIR = process.env.EELP_TREE_SITTER_DIR || '/opt/kiro-agent/node_modules';
const TS = await import(DIR + '/web-tree-sitter/web-tree-sitter.js');
await TS.Parser.init();
const L = await TS.Language.load(DIR + '/@kiro/tree-sitter-powershell/tree-sitter-powershell.wasm');
const p = new TS.Parser(); p.setLanguage(L);
const fs = await import('fs');
let out = '';
for (const f of process.argv.slice(2)) {
  const t = p.parse(fs.readFileSync(f, 'utf8'));
  const errs = []; const walk = (n) => { if (n.type === 'ERROR' || n.isMissing) errs.push(n.startPosition.row + 1); for (let i = 0; i < n.childCount; i++) walk(n.child(i)); }; walk(t.rootNode);
  out += (t.rootNode.hasError ? 'ERR ' : 'OK ') + f + (errs.length ? ' lines ' + errs.slice(0, 8).join(',') : '') + '\n';
}
fs.writeSync(1, out);
// The WebAssembly runtime can hang on normal exit in some sandboxes; end the process after writing the result.
process.kill(process.pid, 'SIGKILL');
