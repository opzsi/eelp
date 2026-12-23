// Parses every app/src/*.pa.yaml with js-yaml (best effort: used when the module is available, see tests/validate.py section 5c)
// and prints one line per file: OK <file> <controls> or ERR <file> <reason>. Every control must have Control: and every property must start with "=".
import fs from 'fs';
import path from 'path';
const dir = process.env.EELP_JS_YAML || '/opt/kiro-agent/node_modules/js-yaml/dist/js-yaml.mjs';
const yaml = await import(dir);
const src = process.argv[2];
for (const f of fs.readdirSync(src).filter((x) => x.endsWith('.pa.yaml')).sort()) {
  try {
    const d = yaml.load(fs.readFileSync(path.join(src, f), 'utf8'));
    let n = 0;
    const bad = [];
    const props = (name, p) => { for (const [k, v] of Object.entries(p || {})) if (!String(v).startsWith('=')) bad.push(name + '.' + k); };
    const walk = (node) => {
      for (const ch of node.Children || []) {
        const [k, v] = Object.entries(ch)[0];
        n++;
        if (!v.Control) bad.push(k + ' has no Control');
        props(k, v.Properties);
        walk(v);
      }
    };
    if (d.Screens) { const [k, v] = Object.entries(d.Screens)[0]; props(k, v.Properties); walk(v); } else props('App', d.App.Properties);
    console.log(bad.length ? 'ERR ' + f + ' ' + bad.slice(0, 3).join(', ') : 'OK ' + f + ' ' + n);
  } catch (e) {
    console.log('ERR ' + f + ' ' + String(e.message).split('\n')[0]);
  }
}
