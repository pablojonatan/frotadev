#!/usr/bin/env python3
"""Gera o recibo R33 em HTML (uma pasta autocontida por card), sem chamar modelo.
Uso: gen_recibo_html.py <config.json>
config: {"card": 4, "titulo": "...", "recibo_md": "...", "patch": "...", "arvore": "<pasta qualidade nova>",
         "exec": ["node testes/provar-regras.cjs", ...], "paginas": [["rótulo", "testes/certo.html"], ...]}
Usa showboat (demo.md com saídas reais, verificável), shot-scraper (prints 390/1280), pygments (diff colorido), markdown (HTML)."""
import html, json, os, re, shutil, subprocess, sys
from pathlib import Path

BASE = Path(os.environ.get("RECIBOS_DIR", Path(__file__).resolve().parent))
V = Path(os.environ.get("RECIBOS_VENV", BASE / ".venv")) / "bin"
cfg = json.load(open(sys.argv[1]))
N = cfg["card"]
out = BASE / f"card-{N}"
if out.exists():
    shutil.rmtree(out)
out.mkdir(parents=True)
tmp = BASE / ".tmp" / f"card-{N}"
shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
demo = out / "demo.md"

def sb(*a, workdir=None, stdin=None):
    cmd = [str(V / "showboat")] + (["--workdir", workdir] if workdir else []) + list(a)
    return subprocess.run(cmd, input=stdin, capture_output=True, text=True)

def note(text):
    sb("note", str(demo), stdin=text)

def shot(src, dest, w):
    subprocess.run([str(V / "shot-scraper"), "shot", src, "-o", str(dest), "-w", str(w), "-b", "chrome", "--wait", "300"], capture_output=True, text=True, timeout=120)
    return dest.exists()

md = Path(cfg["recibo_md"]).read_text(encoding="utf-8")
secs = {}
cur = "topo"
for ln in md.splitlines():
    m = re.match(r"^## (\d)\. ", ln)
    if m:
        cur = m.group(1)
    secs.setdefault(cur, []).append(ln)
S = lambda k: "\n".join(secs.get(k, [])).strip()

sb("init", str(demo), cfg["titulo"])
topo = [l for l in secs.get("topo", []) if not l.startswith("# ")]
note("\n".join(topo).strip() + "\n\nRecibo gerado com showboat: os blocos de comando abaixo têm a saída real e podem ser conferidos de novo com: showboat verify demo.md")
note(S("1"))
shutil.copy(cfg["patch"], out / Path(cfg["patch"]).name)
d = subprocess.run([str(V / "pygmentize"), "-l", "diff", "-f", "html", "-O", f"full,style=friendly,title=Diff do card #{N}", cfg["patch"]], capture_output=True, text=True).stdout
d = d.replace("<head>", '<head><meta name="viewport" content="width=device-width, initial-scale=1"><style>body{margin:0;padding:8px;font-size:12px} pre{white-space:pre-wrap;word-break:break-word}</style>', 1)
(out / "diff.html").write_text(d, encoding="utf-8")
note(S("2") + f"\n\n**[Ver o diff colorido](diff.html)** · [baixar o patch]({Path(cfg['patch']).name})")
note(S("3"))
note("### Prova rodada agora (saída real)")
proof_txt = []
for c in cfg["exec"]:
    r = sb("exec", str(demo), "bash", c, workdir=cfg["arvore"])
    proof_txt.append(f"$ {c}\n{r.stdout}")
ph = tmp / "prova.html"
ph.write_text('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><style>body{font:13px/1.45 ui-monospace,monospace;margin:12px;background:#0f172a;color:#e2e8f0} pre{white-space:pre-wrap;word-break:break-word}</style><h3 style="font-family:sans-serif">Prova do card #' + str(N) + '</h3><pre>' + html.escape("\n".join(proof_txt)) + "</pre>", encoding="utf-8")
note("### Prints da prova (depois)")
for w in (390, 1280):
    p = tmp / f"prova-{w}.png"
    if shot(str(ph), p, w):
        sb("image", str(demo), f"![Prova, tela de {w}px]({p})")
if cfg.get("paginas"):
    note("### Páginas de teste usadas na prova (caso certo e caso errado de propósito)")
    for rot, rel in cfg["paginas"]:
        for w in (390, 1280):
            p = tmp / f"{Path(rel).stem}-{w}.png"
            if shot(str(Path(cfg["arvore"]) / rel), p, w):
                sb("image", str(demo), f"![{rot}, {w}px]({p})")
Q = chr(96)
FENCE = chr(96) * 3
if cfg.get("verificacao"):
    v = cfg["verificacao"]
    ev = Path(v["evidencia"])
    note("### Verificação no app real (R34)\n\nRodado como o usuário roda, contra o site publicado. Páginas de teste isoladas sozinhas não contam. Skill: " + Q + v["skill"] + Q + ". Evidência: " + Q + str(ev) + Q + ".\n\n**Ação (comando):**\n" + FENCE + "\n" + (ev / "comando.txt").read_text(encoding="utf-8").strip() + "\n" + FENCE)
    rel = (ev / "relatorio" / "relatorio.md").read_text(encoding="utf-8")
    linhas = [l for l in rel.splitlines() if re.match(r"^- \*\*(R28|R30) ", l)]
    cab = [l for l in rel.splitlines() if l.startswith("**") or l.startswith("# Verificação")]
    note("**Estado resultante (relatório):** " + " · ".join(x.strip("*# ") for x in cab) + "\n\n" + "\n".join(linhas))
    note("**Efeitos colaterais (arquivos criados pela rodada):**\n" + FENCE + "\n" + (ev / "efeitos.txt").read_text(encoding="utf-8").strip() + "\n" + FENCE)
    for nome, rot in (("celular-topo.png", "Sigil publicado, celular 390px"), ("computador-topo.png", "Sigil publicado, computador")):
        if (ev / "relatorio" / nome).exists():
            shutil.copy(ev / "relatorio" / nome, out / ("real-" + nome))
            note(f"![{rot}](real-{nome})")
note(S("4"))
note(S("5"))
if cfg.get("decisions") and Path(cfg["decisions"]).exists():
    shutil.copy(cfg["decisions"], out / "decisions.tsv")
    rows = [l.rstrip("\n").split("\t") for l in Path(cfg["decisions"]).read_text(encoding="utf-8").splitlines() if l.strip()]
    esc = lambda x: x.replace("|", "\\|")
    tab = ["| " + " | ".join(esc(x) for x in r) + " |" for r in rows]
    tab.insert(1, "|" + "---|" * len(rows[0]))
    note("## 6. Decisões (log do card, R35)\n\nInclui as decisões que ninguém pediu (marcadas 'não pedida'). Fonte: [decisions.tsv](decisions.tsv).\n\n" + "\n".join(tab))
else:
    note(S("6"))
if cfg.get("blast") and Path(cfg["blast"]).exists():
    shutil.copy(cfg["blast"], out / "blast-radius.md")
    note("## O que pode quebrar (R36)\n\n" + Path(cfg["blast"]).read_text(encoding="utf-8").strip())
note(S("7"))
from render_recibo import render
render(demo, out, cfg["titulo"])
print(out, sorted(os.listdir(out)))
