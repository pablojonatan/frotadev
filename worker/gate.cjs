#!/usr/bin/env node
'use strict';
// Portão automático do card #4. Uso: node gate.cjs <pasta qualidade nova>
// Última linha da saída: JSON {passou, resumo, problemas, prova}.
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const dst = path.resolve(process.argv[2]);
const ORIG = path.join(__dirname, 'entrada', 'qualidade', 'verificar.cjs');
const ALL = ['R25', 'R26', 'R27', 'R28', 'R29', 'R30', 'R31', 'R32'];
const MUST_AUTO = ['R25', 'R26', 'R28'];
const probs = [];
const prova = [];
const need = ['regras-site.cjs', 'testes/provar-regras.cjs', 'testes/certo.html', 'testes/errado.html', 'verificar.cjs'];
for (const f of need) if (!fs.existsSync(path.join(dst, f))) probs.push('arquivo faltando: ' + f);
function done() {
  const passou = probs.length === 0;
  console.log(JSON.stringify({ passou, resumo: passou ? 'todas as checagens do portão passaram' : probs.length + ' problema(s)', problemas: probs, prova: prova.join('\n') }));
  process.exit(0);
}
if (probs.length) done();
for (const f of ['verificar.cjs', 'regras-site.cjs', 'testes/provar-regras.cjs']) {
  const r = spawnSync('node', ['--check', path.join(dst, f)], { encoding: 'utf8' });
  if (r.status !== 0) probs.push('sintaxe inválida em ' + f + ': ' + (r.stderr || '').split('\n').slice(0, 4).join(' '));
}
const mod = fs.readFileSync(path.join(dst, 'regras-site.cjs'), 'utf8');
const reqs = [...mod.matchAll(/require\(\s*['"]([^'"]+)['"]\s*\)/g)].map(m => m[1]);
const okReq = new Set(['fs', 'path', 'url', 'node:fs', 'node:path', 'node:url']);
for (const r of reqs) if (!okReq.has(r)) probs.push('regras-site.cjs usa dependência não permitida: ' + r + ' (só módulos nativos fs/path/url)');
if (/\bfetch\s*\(|child_process|\bhttps?\.request|\beval\s*\(/.test(mod)) probs.push('regras-site.cjs não pode fazer rede, eval nem rodar processos; ele só analisa o HTML que recebe');
const ver = fs.readFileSync(path.join(dst, 'verificar.cjs'), 'utf8');
if (!/require\(\s*['"]\.\/regras-site(\.cjs)?['"]\s*\)/.test(ver)) probs.push("verificar.cjs não faz require('./regras-site.cjs')");
if (!/checarHtml\s*\(/.test(ver)) probs.push('verificar.cjs não chama checarHtml(...)');
const orig = fs.readFileSync(ORIG, 'utf8');
const newLines = new Set(ver.split('\n').map(l => l.trim()));
const origLines = orig.split('\n').map(l => l.trim()).filter(l => l.length > 3);
const kept = origLines.filter(l => newLines.has(l)).length;
if (kept / origLines.length < 0.95) probs.push('verificar.cjs perdeu ' + (origLines.length - kept) + ' linhas do original; as checagens existentes precisam ficar como estão');
for (const m of orig.matchAll(/check\('([^']+)'/g)) if (!ver.includes("check('" + m[1] + "'")) probs.push('checagem existente removida do verificar.cjs: ' + m[1]);
if (probs.length) done();
// carrega o módulo num processo separado e roda nos dois casos
const probe = String.raw`
const fs = require('fs');
const m = require(process.argv[1] + '/regras-site.cjs');
const out = { auto: m.REGRAS_AUTOMATICAS, man: m.REGRAS_MANUAIS, tipo: typeof m.checarHtml, certo: null, errado: null };
if (typeof m.checarHtml === 'function') {
  out.certo = m.checarHtml(fs.readFileSync(process.argv[1] + '/testes/certo.html', 'utf8'), {});
  out.errado = m.checarHtml(fs.readFileSync(process.argv[1] + '/testes/errado.html', 'utf8'), {});
}
console.log(JSON.stringify(out));
`;
const pr = spawnSync('node', ['-e', probe, dst], { encoding: 'utf8', timeout: 30000, cwd: dst });
let o;
try { o = JSON.parse(pr.stdout.trim().split('\n').pop()); }
catch (e) { probs.push('não consegui carregar regras-site.cjs: ' + (pr.stderr || '').split('\n').slice(0, 5).join(' ')); done(); }
if (o.tipo !== 'function') probs.push('regras-site.cjs precisa exportar checarHtml(html, opcoes)');
if (!Array.isArray(o.auto)) probs.push('regras-site.cjs precisa exportar REGRAS_AUTOMATICAS (array de ids)');
if (!o.man || typeof o.man !== 'object' || Array.isArray(o.man)) probs.push('regras-site.cjs precisa exportar REGRAS_MANUAIS (objeto id -> motivo)');
if (probs.length) done();
const man = Object.keys(o.man);
for (const id of ALL) {
  const a = o.auto.includes(id), b = man.includes(id);
  if (a && b) probs.push(id + ' está em REGRAS_AUTOMATICAS e em REGRAS_MANUAIS ao mesmo tempo');
  if (!a && !b) probs.push(id + ' não aparece em REGRAS_AUTOMATICAS nem em REGRAS_MANUAIS');
  if (b && String(o.man[id]).trim().length < 15) probs.push(id + ': motivo em REGRAS_MANUAIS curto demais');
}
for (const id of [...o.auto, ...man]) if (!ALL.includes(id)) probs.push('regra fora do escopo R25–R32: ' + id);
for (const id of MUST_AUTO) if (!o.auto.includes(id)) probs.push(id + ' é regra de design/texto e precisa de checagem automática (R27)');
const valid = new Set(['ok', 'falha', 'aviso']);
for (const [nome, res] of [['certo', o.certo], ['errado', o.errado]]) {
  if (!Array.isArray(res)) { probs.push('checarHtml no caso ' + nome + ' não devolveu array'); continue; }
  for (const r of res) if (!r || !ALL.includes(r.regra) || !valid.has(r.status) || typeof r.check !== 'string' || !Array.isArray(r.details)) { probs.push('resultado mal formado no caso ' + nome + ': ' + JSON.stringify(r).slice(0, 150)); break; }
}
if (probs.length) done();
prova.push('PROVA R27 (rodada pelo portão, independente do script do modelo)');
prova.push('regra | caso certo | caso errado de propósito');
for (const id of o.auto) {
  const c = o.certo.filter(r => r.regra === id), e = o.errado.filter(r => r.regra === id);
  const cs = c.length ? (c.some(r => r.status === 'falha') ? 'FALHA' : 'ok') : 'sem resultado';
  const es = e.length ? (e.some(r => r.status === 'falha') ? 'FALHA' : 'ok') : 'sem resultado';
  prova.push(id + ' | ' + cs + ' | ' + es + ' | ' + c.concat(e).map(r => r.check).filter((v, i, a) => a.indexOf(v) === i).join('; '));
  if (cs !== 'ok') probs.push(id + ': no caso certo a checagem devia passar e deu ' + cs + ' (' + c.filter(r => r.status === 'falha').map(r => r.details.join(', ')).join(' | ').slice(0, 200) + ')');
  if (es !== 'FALHA') probs.push(id + ': no caso errado de propósito a checagem devia FALHAR e deu ' + es);
}
for (const id of man) prova.push(id + ' | manual | ' + String(o.man[id]).slice(0, 160));
const t = spawnSync('node', ['testes/provar-regras.cjs'], { encoding: 'utf8', timeout: 60000, cwd: dst });
prova.push('', '$ node testes/provar-regras.cjs  (código ' + t.status + ')', (t.stdout || '').slice(-3000), (t.stderr || '').slice(-800));
if (t.status !== 0) probs.push('testes/provar-regras.cjs terminou com código ' + t.status + ' (esperado 0)');
done();
