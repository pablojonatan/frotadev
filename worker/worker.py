#!/usr/bin/env python3
"""Trabalhador genérico (VPS, akdemo). Cards pequenos de regra do portão.
Construtor DeepSeek (Adaption, reasoning_effort=medium). Revisor Qwen4 (Adaption), reserva Gemma 4 31B (Vercel).
Só defeito BLOQUEANTE devolve; ressalvas vão para o Pablo. Máx. 2 devoluções, depois vai para human com as pendências.
Lê o interruptor (card SWITCH_CARD) antes de cada card e de cada chamada a modelo; nunca altera esse card."""
import json, os, re, signal, subprocess, sys, time, datetime, difflib, urllib.request, urllib.error
from pathlib import Path

W = Path("/opt/akdemo/work/card4")
S = W / "split"
LOG = W / "worker.log"
CLI = "/opt/akdemo/venv/bin/agent-kanban"
BOARD, AGENT = "demo", "deepseek-worker"
SWITCH = int(os.environ.get("SWITCH_CARD", "0"))
MAX_RETURNS = 2
ADAPTION = "https://api.prod.adaptionlabs.ai/api/v1/chat/completions"
VERCEL = "https://ai-gateway.vercel.sh/v1/chat/completions"
BUILDER = ("adaption", "deepseek-v4.1-flash-1017", {"reasoning_effort": "medium"})
REVIEWERS = [("adaption", "qwen4-35b-a3b", {}), ("vercel", "google/gemma-4-31b-it", {})]
usage = []
cur = {"card": None, "held": False, "finished": False}

def deadline():
    now = datetime.datetime.now(datetime.timezone.utc)
    d = now.replace(hour=4, minute=0, second=0, microsecond=0)
    if d <= now:
        d += datetime.timedelta(days=1)
    return d.timestamp()
DEADLINE = deadline()

def scrub(s):
    s = str(s)
    for k in (os.environ.get("ADAPTION_API_KEY", ""), os.environ.get("AI_GATEWAY_API_KEY", "")):
        if len(k) > 8:
            s = s.replace(k, "[REDACTED]")
    return s

def log(m):
    line = time.strftime("%H:%M:%S ") + scrub(m)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)

def kb(*a):
    p = subprocess.run([CLI, *map(str, a)], capture_output=True, text=True, timeout=90, cwd="/opt/akdemo")
    if p.returncode != 0:
        log(f"kanban {' '.join(map(str, a[:2]))} rc={p.returncode}: {p.stderr.strip()[:300]}")
    return p

def note(card, text, status=None, report=None):
    a = ["update", card, AGENT, "--board", BOARD, "--note", scrub(text)[:1800]]
    if status:
        a += ["--status", status]
    if report is not None:
        a += ["--report", scrub(report)]
    p = kb(*a)
    log(f"card #{card} nota{' + ' + status if status else ''}: rc={p.returncode} {scrub(text)[:220]}")
    return p.returncode == 0

class Stop(Exception):
    pass

def guard(step):
    if time.time() > DEADLINE - 240:
        raise Stop(f"horário limite (01:00, Bahia) antes de: {step}")
    p = kb("show", SWITCH, "--board", BOARD, "--json")
    try:
        st = json.loads(p.stdout)["status"]
    except Exception:
        st = "ilegível"
    log(f"interruptor #{SWITCH}: {st} (antes de: {step})")
    if st != "todo":
        raise Stop(f"interruptor 'Fábrica ligada' (#{SWITCH}) em '{st}' (antes de: {step})")

def on_term(s, f):
    raise Stop("sinal de parada (systemctl stop ou horário limite 01:00)")

def call(provider, model, extra, messages, max_tokens):
    url, key = (ADAPTION, os.environ.get("ADAPTION_API_KEY", "")) if provider == "adaption" else (VERCEL, os.environ.get("AI_GATEWAY_API_KEY", ""))
    if not key:
        raise RuntimeError(f"sem chave para {provider}")
    payload = {"model": model, "messages": messages, "temperature": 0, "max_tokens": max_tokens}
    payload.update(extra)
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", "Bearer " + key)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            data = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        det = scrub(e.read().decode(errors="replace"))[:300]
        usage.append({"card": cur["card"], "provedor": provider, "modelo": model, "http": e.code, "erro": det})
        raise RuntimeError(f"{provider} HTTP {e.code}: {det}")
    except Stop:
        raise
    except Exception as e:
        usage.append({"card": cur["card"], "provedor": provider, "modelo": model, "erro": scrub(e)[:200]})
        raise RuntimeError(f"{provider}: {scrub(e)[:200]}")
    u = data.get("usage") or {}
    ch = data["choices"][0]
    usage.append({"card": cur["card"], "provedor": provider, "modelo": data.get("model", model), "usage": u, "finish": ch.get("finish_reason"), "segundos": round(time.time() - t0, 1)})
    (S / "usage.json").write_text(scrub(json.dumps(usage, ensure_ascii=False, indent=2)))
    log(f"{provider}/{model} ok em {time.time()-t0:.0f}s usage={json.dumps(u)} finish={ch.get('finish_reason')}")
    return ch["message"].get("content") or ""

FILE_RE = re.compile(r"=== ARQUIVO: (\S+) ===\n(.*?)\n=== FIM ===", re.S)

def group(probs):
    """Agrupa erros parecidos: mesma chave (texto antes de ':' ou do '(') vira uma linha só."""
    g = {}
    for p in probs:
        k = re.split(r"[:(]", p, 1)[0].strip()[:80]
        g.setdefault(k, []).append(p)
    out = []
    for k, v in g.items():
        out.append(v[0] if len(v) == 1 else f"{k} ({len(v)} ocorrências): " + " | ".join(x[len(k):].strip(' :')[:160] for x in v[:4]))
    return out

def run_card(c):
    cid, rule, d = c["id"], c["regra"], S / c["dir"]
    cur.update(card=cid, held=False, finished=False)
    guard(f"pegar o card #{cid}")
    cl = kb("claim", AGENT, "--board", BOARD, "--id", cid, "--lease", "3600", "--json")
    if cl.returncode != 0:
        return {"card": cid, "resultado": "claim falhou"}
    cur["held"] = True
    note(cid, f"deepseek-worker pegou o card. Construtor DeepSeek (reasoning_effort=medium); revisor Qwen4. Só defeito bloqueante devolve (máx. 2).", "in_progress")
    spec = (d / "spec.md").read_text(encoding="utf-8")
    cases = "\n\n".join(f"--- {f.name} ---\n{f.read_text(encoding='utf-8')}" for f in sorted(d.glob("*.html")))
    msgs = [{"role": "system", "content": (S / "prompt_construtor.md").read_text(encoding="utf-8")},
            {"role": "user", "content": f"ESPECIFICAÇÃO ({rule}):\n{spec}\n\nCASOS DE TESTE:\n{cases}"}]
    hist, prev_mod, prev_rev, last = [], None, None, None
    for rnd in range(1, MAX_RETURNS + 2):
        guard(f"construção #{cid} rodada {rnd}")
        out, err = "", None
        for tent in range(2):
            try:
                eff = "medium" if tent == 0 else "low"  # a Adaption está recusando "medium" (HTTP 400); cai para "low"
                out = call(BUILDER[0], BUILDER[1], {"reasoning_effort": eff}, msgs, 16000)
                if not out.strip():
                    raise RuntimeError("resposta vazia (gastou o limite em raciocínio)")
                err = None
                break
            except RuntimeError as e:
                err = e
                log(f"#{cid} rodada {rnd}: erro no construtor (chamada {tent+1}/2, não conta como devolução): {e}")
                time.sleep(3)
                guard(f"nova chamada #{cid} rodada {rnd}")
        if err is not None:
            hist.append({"rodada": rnd, "erro": str(err)[:200]})
            note(cid, f"Rodada {rnd}: o DeepSeek falhou 2 vezes seguidas ({scrub(err)[:160]}).")
            continue
        (d / f"resposta{rnd}.md").write_text(scrub(out), encoding="utf-8")
        m = FILE_RE.search(out)
        mod = (m.group(2) + "\n") if m else ""
        mp = d / f"modulo{rnd}.cjs"
        mp.write_text(mod, encoding="utf-8")
        g = subprocess.run(["node", str(S / "gate2.cjs"), str(mp), str(d), rule], capture_output=True, text=True, timeout=120)
        try:
            rep = json.loads(g.stdout.strip().splitlines()[-1])
        except Exception:
            rep = {"passou": False, "problemas": ["portão não rodou: " + scrub(g.stderr)[:300]], "prova": ""}
        if not m:
            rep = {"passou": False, "problemas": ["nenhum bloco '=== ARQUIVO: modulo.cjs ===' na resposta"], "prova": ""}
        (d / f"gate{rnd}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2))
        log(f"#{cid} rodada {rnd}: portão {'PASSOU' if rep['passou'] else 'FALHOU'} {rep['problemas'][:4]}")
        rv = None
        if rep["passou"]:
            ctx = f"ESPECIFICAÇÃO:\n{spec}\n\nRESULTADO DO PORTÃO:\n{rep['prova']}\n\nMÓDULO:\n{mod}"
            if prev_mod is not None and prev_rev is not None:
                diff = "".join(difflib.unified_diff(prev_mod.splitlines(True), mod.splitlines(True), "anterior", "atual"))
                ctx += f"\n\nREVISÃO ANTERIOR:\n{json.dumps(prev_rev, ensure_ascii=False)}\n\nDIFF DESDE A VERSÃO ANTERIOR (revise só isto e se os bloqueantes anteriores foram resolvidos):\n{diff}"
            for prov, model, extra in REVIEWERS:
                guard(f"revisão #{cid} ({model})")
                try:
                    o = call(prov, model, extra, [{"role": "system", "content": (S / "prompt_revisor.md").read_text(encoding="utf-8")}, {"role": "user", "content": ctx}], 28000)
                    v = json.loads(re.search(r"\{.*\}", o, re.S).group(0))
                    rv = {"modelo": model, "bloqueantes": [str(x) for x in v.get("bloqueantes", [])][:10], "ressalvas": [str(x) for x in v.get("ressalvas", [])][:10]}
                    break
                except Stop:
                    raise
                except Exception as e:
                    log(f"revisor {model} falhou: {scrub(e)[:200]}")
            log(f"#{cid} rodada {rnd}: revisor {rv and rv['modelo']}: bloqueantes={len(rv['bloqueantes']) if rv else '?'} ressalvas={len(rv['ressalvas']) if rv else '?'}")
        hist.append({"rodada": rnd, "portao": rep["passou"], "problemas_portao": rep["problemas"][:10], "revisor": rv})
        last = (rnd, mod, rep, rv)
        if rep["passou"] and (rv is None or not rv["bloqueantes"]):
            return deliver(c, d, last, hist, pend=[] if rv else ["nenhum revisor respondeu; só o portão conferiu"])
        if rnd > MAX_RETURNS:
            break
        probs = group(rep["problemas"] if not rep["passou"] else rv["bloqueantes"])
        who = "O portão automático reprovou" if not rep["passou"] else f"O revisor ({rv['modelo']}) apontou defeitos BLOQUEANTES"
        note(cid, f"Rodada {rnd}: {who}; devolvendo ({rnd}/{MAX_RETURNS}): " + "; ".join(probs[:3]))
        fb = who + " (erros parecidos agrupados):\n" + "\n".join("- " + p for p in probs)
        if rnd + 1 == MAX_RETURNS + 1:
            fb += "\n\nÚltima chance: mude de abordagem. Reescreva o módulo do zero, de forma mais simples e literal à especificação, em vez de remendar."
        if rep["passou"]:
            prev_mod, prev_rev = mod, rv
        msgs += [{"role": "assistant", "content": out[:40000]}, {"role": "user", "content": fb + "\n\nDevolva o módulo COMPLETO no mesmo formato."}]
    if last is None:
        note(cid, "Sem entrega: todas as chamadas ao construtor falharam. Card vai para você decidir.", "human")
        cur["finished"] = True
        return {"card": cid, "resultado": "sem entrega", "hist": hist}
    rnd, mod, rep, rv = last
    pend = (rep["problemas"] if not rep["passou"] else (rv["bloqueantes"] if rv else []))
    return deliver(c, d, last, hist, pend=["PENDENTE: " + p for p in group(pend)])

def deliver(c, d, last, hist, pend):
    cid, rule = c["id"], c["regra"]
    rnd, mod, rep, rv = last
    out = S / "entrega" / c["dir"]
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{c['dir']}.cjs").write_text(mod, encoding="utf-8")
    (out / "prova.txt").write_text(rep.get("prova", ""), encoding="utf-8")
    (out / "historico.json").write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")
    ress = (rv["ressalvas"] if rv else [])
    ok = rep["passou"] and not pend
    head = (f"{'Pronto para aprovar' if ok else 'Vai para você com pendências (limite de 2 devoluções)'}. {rule}, rodadas: {rnd}. "
            f"Portão: {'PASSOU' if rep['passou'] else 'FALHOU'}. Revisor: {rv['modelo'] + ', ' + str(len(rv['bloqueantes'])) + ' bloqueante(s)' if rv else 'sem veredito'}. "
            f"Módulo: /opt/akdemo/work/card4/split/entrega/{c['dir']}/{c['dir']}.cjs; prova: .../prova.txt. Nada aplicado em /workspace/fabrica.")
    items = pend + ["Ressalva: " + r for r in ress]
    txt = head + (" | " + " | ".join(x[:220] for x in items[:8]) if items else "")
    F = chr(96) * 3
    report = f"## {rule}\n\n{head}\n\n" + "".join(f"- {x}\n" for x in items) + f"\n### Prova\n{F}\n{rep.get('prova','')}\n{F}\n\n### Módulo\n{F}js\n{mod}\n{F}\n"
    # Recibo R33 no topo da descrição (o que a gaveta mostra primeiro); a especificação original fica abaixo.
    try:
        sys.path.insert(0, str(S))
        from recibo import recibo, checks_de_prova
        nome = f"qualidade/regras/{c['dir']}.cjs"
        patch = "".join(difflib.unified_diff([], mod.splitlines(True), "/dev/null", "b/" + nome))
        patch = f"diff -ruN a/{nome} b/{nome}\n" + patch.replace("@@ -0,0 ", "@@ -0,0 ", 1)
        (out / f"{c['dir']}.patch").write_text(patch, encoding="utf-8")
        nrodadas = len([h for h in hist if "portao" in h])
        rc = recibo(f"card #{cid}, checagem {rule}",
            [f"Arquivo novo com a checagem automática da {rule}, escrito pelo DeepSeek e conferido pelo portão e pelo revisor {rv['modelo'] if rv else '(nenhum)'}.",
             f"O portão rodou a checagem nos casos fixos do card (certo, errado e burlas): {'todos como esperado' if rep['passou'] else 'nem todos como esperado'}.",
             f"Rodadas: {rnd}; devoluções usadas: {max(0, nrodadas - 1)} de {MAX_RETURNS}.",
             "Ainda não está ligada ao verificar.cjs: entra no registro (regras-site.cjs) quando você aprovar."],
            patch, [f"/opt/akdemo/work/card4/split/entrega/{c['dir']}/{c['dir']}.patch"],
            ("a regra só era conferida à mão.", f"a função checar() da {rule} reprova os casos errados e as burlas da especificação e passa o caso certo."),
            checks_de_prova(rep.get("prova", ""), rule),
            ress, pend or [],
            ["# nada foi aplicado em /workspace/fabrica; para aplicar:", f"patch -p1 -d /workspace/fabrica < {c['dir']}.patch",
             "# para desfazer depois de aplicado:", f"patch -p1 -R -d /workspace/fabrica < {c['dir']}.patch"],
            {nome: f"arquivo novo: checagem {rule}"}, "Aprovar = Done. Devolver = Answer com o motivo.")
        rc = rc.replace("## 6. Decisões que ninguém pediu", "## 6. Decisões que ninguém pediu / pendências")
        (out / "recibo.md").write_text(rc, encoding="utf-8")
        old = json.loads(kb("show", cid, "--board", BOARD, "--full", "--json").stdout or "{}").get("description", "")
        kb("update", cid, AGENT, "--board", BOARD, "--desc", rc + "\n\n---\n\n## Especificação original\n\n" + old)
        from recibo_html import publicar
        u1, u2 = publicar(cid, f"Recibo do card #{cid}: checagem {rule}", rc, patch, f"{c['dir']}.patch", rep.get("prova", ""))
        txt = f"Recibo (R33): {u1} (ou {u2}). " + txt
    except Exception as e:
        log(f"recibo #{cid} falhou: {scrub(e)[:200]}")
    note(cid, txt, "human", report)
    cur["finished"] = True
    return {"card": cid, "resultado": "human", "ok": ok, "rodadas": rnd}

def main():
    signal.signal(signal.SIGTERM, on_term)
    cards = json.loads((S / "cards.json").read_text())
    log(f"início (cards pequenos {[c['id'] for c in cards]}); interruptor #{SWITCH}")
    res = []
    for c in cards:
        st = json.loads(kb("show", c["id"], "--board", BOARD, "--json").stdout or "{}").get("status")
        if st != "todo":
            log(f"#{c['id']} está em {st}; pulando")
            continue
        res.append(run_card(c))
    (S / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    code = 2
    try:
        code = main()
    except Stop as e:
        log(f"parado: {e}")
        if cur["card"] and cur["held"] and not cur["finished"]:
            p = kb("pause", cur["card"], AGENT, "--board", BOARD, "--until", "+12h", "--note", f"Pausado: {e}.")
            if p.returncode != 0:
                note(cur["card"], f"Parado: {e}. Devolvido para To do.", "todo")
        code = 3
    finally:
        (S / "usage.json").write_text(scrub(json.dumps(usage, ensure_ascii=False, indent=2)))
        log(f"fim, código {code}")
    sys.exit(code)
