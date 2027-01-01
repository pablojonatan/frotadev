#!/usr/bin/env python3
"""Valida fabrica.yaml (na mesma pasta) e o agents.yaml apontado por ele; imprime um resumo curto.
Uso: python3 fabrica_check.py [fabrica.yaml]
Saída: 0 se passou, 1 se falhou. Não altera nenhum arquivo."""
import re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
try:
    import yaml
except ImportError:  # PyYAML só existe no venv do worker
    import os
    venv = HERE / "agent-kanban/worker/.venv/bin/python"
    if venv.exists() and Path(sys.prefix).resolve() != venv.parent.parent.resolve():
        os.execv(str(venv), [str(venv), __file__, *sys.argv[1:]])
    sys.exit("PyYAML não encontrado")

CFG = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "fabrica.yaml"
REGRAS = HERE / "regras.yaml"
ORDEM = ["adaption", "vercel-token-pass", "opencode-go-principal", "opencode-go-reserva", "opencode-zen"]
TOPO = ["schemaVersion", "name", "repositories", "runners", "blueprint", "scorers",
        "benchmarks", "x-provedores", "x-quadro", "x-recibo", "x-regras", "x-segredos",
        "x-agentes", "x-padroes"]
CAMPOS_PADRAO = ["quando", "evitar_quando", "modelo", "limite", "exemplo", "fonte"]
SEGREDO = re.compile(r"(" + "sk" + r"-[A-Za-z0-9_-]{16,}|Bearer\s+[A-Za-z0-9._-]{16,}|[A-Za-z0-9_-]{40,})")

erros, avisos = [], []

def refs(obj, chave):
    """Todos os valores de campos com esse nome, em qualquer nível."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == chave:
                yield from (v if isinstance(v, list) else [v])
            yield from refs(v, chave)
    elif isinstance(obj, list):
        for v in obj:
            yield from refs(v, chave)

def main():
    try:
        cfg = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"FALHOU: YAML inválido: {e}"); return 1
    if not isinstance(cfg, dict):
        print("FALHOU: raiz não é um mapa"); return 1

    for k in TOPO:
        if k not in cfg:
            erros.append(f"falta a chave de topo '{k}'")

    # provedores na ordem combinada
    ordem = [p.get("id") for p in (cfg.get("x-provedores") or {}).get("ordem", [])]
    if ordem != ORDEM:
        erros.append(f"ordem de provedores {ordem} != {ORDEM}")
    prio = [p.get("prioridade") for p in (cfg.get("x-provedores") or {}).get("ordem", [])]
    if prio != list(range(1, len(ORDEM) + 1)):
        erros.append(f"prioridades fora de ordem: {prio}")
    for p in (cfg.get("x-provedores") or {}).get("ordem", []):
        ch = str(p.get("chave", ""))
        if not (ch.startswith(("env:", "file:")) or ch == "pendente"):
            erros.append(f"provedor {p.get('id')}: chave deve ser env:NOME, file:NOME ou pendente")

    # regras referenciadas existem em regras.yaml
    existentes = {r["id"] for r in yaml.safe_load(REGRAS.read_text(encoding="utf-8"))["regras"]}
    _ap = CFG.parent / str(cfg.get("x-agentes") or "agents.yaml")
    texto_ag = _ap.read_text(encoding="utf-8") if _ap.exists() else ""
    usadas = set(re.findall(r"\bR\d{2}\b", CFG.read_text(encoding="utf-8") + texto_ag))
    faltando = sorted(usadas - existentes)
    sem_regra = [x for x in ("R34", "R35", "R36") if x not in existentes]
    if sem_regra:
        erros.append(f"regras novas ausentes em regras.yaml: {sem_regra}")
    if faltando:
        erros.append(f"regras citadas que não existem em regras.yaml: {faltando}")

    # agents.yaml: workers e padrões
    ag = {}
    ag_path = CFG.parent / str(cfg.get("x-agentes") or "agents.yaml")
    if not ag_path.exists():
        erros.append(f"arquivo de agentes não encontrado: {ag_path.name}")
    else:
        try:
            ag = yaml.safe_load(ag_path.read_text(encoding="utf-8")) or {}
        except Exception as e:
            erros.append(f"{ag_path.name} inválido: {e}")
    if cfg.get("x-padroes") and cfg.get("x-padroes") != ag_path.name:
        erros.append(f"x-padroes aponta para {cfg.get('x-padroes')}, esperado {ag_path.name}")
    if "workers" in cfg:
        erros.append("workers deve ficar só em agents.yaml")
    wdefs = ag.get("workers") or cfg.get("workers") or {}

    # padrões e roteador
    padroes = ag.get("x-padroes") or {}
    rot = padroes.get("roteador") or {}
    nomes = set(padroes) - {"roteador"}
    if not rot:
        erros.append("falta x-padroes.roteador em agents.yaml")
    if not 5 <= len(nomes) <= 7:
        avisos.append(f"{len(nomes)} padrões (meta 5 a 7)")
    for nome, pd in padroes.items():
        if nome == "roteador":
            continue
        for c in CAMPOS_PADRAO:
            if not str((pd or {}).get(c, "")).strip():
                erros.append(f"padrão {nome}: falta o campo '{c}'")
        fonte = str((pd or {}).get("fonte", ""))
        if fonte and not fonte.startswith("https://"):
            erros.append(f"padrão {nome}: fonte não é URL")
    escolhidos = []
    for i, passo in enumerate(rot.get("ordem") or [], 1):
        alvo = (passo or {}).get("padrao")
        escolhidos.append(alvo)
        if not (passo or {}).get("se"):
            erros.append(f"roteador passo {i}: falta 'se'")
        if alvo not in nomes:
            erros.append(f"roteador passo {i}: padrão inexistente '{alvo}'")
    if not rot.get("ordem"):
        erros.append("roteador sem 'ordem'")
    for nome in sorted(nomes - set(escolhidos)):
        avisos.append(f"padrão {nome} nunca é escolhido pelo roteador")
    pont = [st.get("x-roteador") for st in ((cfg.get("blueprint") or {}).get("stages") or {}).values()
            if isinstance(st, dict) and st.get("x-roteador")]
    if not pont:
        erros.append("nenhuma etapa do blueprint aponta para o roteador (x-roteador)")
    for pt in pont:
        arq, _, frag = str(pt).partition("#")
        if arq != ag_path.name or frag != "x-padroes/roteador":
            erros.append(f"x-roteador inválido: {pt}")
    linhas_ag = len(ag_path.read_text(encoding="utf-8").splitlines()) if ag_path.exists() else 0

    # referências cruzadas
    workers = set(wdefs)
    runners = set(cfg.get("runners") or {})
    stages = ((cfg.get("blueprint") or {}).get("stages") or {})
    foremen = [w for w, d in wdefs.items() if (d or {}).get("workerRole") == "foreman"]
    if len(foremen) != 1:
        erros.append(f"deve haver exatamente 1 foreman, achei {foremen}")
    for w in refs(cfg.get("blueprint"), "worker"):
        if w not in workers:
            erros.append(f"blueprint cita worker inexistente: {w}")
    for r in refs(wdefs, "runner"):
        if r not in runners:
            erros.append(f"worker cita runner inexistente: {r}")
    for nome, st in stages.items():
        edges = st.get("to")
        alvos = [edges] if isinstance(edges, str) else [e["to"] if isinstance(e, dict) else e for e in (edges or [])]
        for a in alvos:
            if a != "end" and a not in stages:
                erros.append(f"etapa {nome} aponta para etapa inexistente: {a}")
    for s in refs(cfg.get("scorers"), "stages"):
        for a in (s if isinstance(s, list) else [s]):
            if a not in stages:
                erros.append(f"scorer cita etapa inexistente: {a}")
    provs = set(ordem)
    for nome, b in (cfg.get("benchmarks") or {}).items():
        if b.get("stage") and b["stage"] not in stages:
            erros.append(f"benchmark {nome} cita etapa inexistente: {b['stage']}")
        for s in b.get("x-scorers", []):
            if s not in (cfg.get("scorers") or {}):
                erros.append(f"benchmark {nome} cita scorer inexistente: {s}")
        confs = b.get("configurations", [])
        if len(confs) < 2:
            erros.append(f"benchmark {nome} precisa de pelo menos 2 configurações para comparar")
        for c in confs:
            if c.get("x-provedor") not in provs:
                erros.append(f"benchmark {nome}: provedor desconhecido {c.get('x-provedor')}")
            if c.get("worker") not in workers:
                erros.append(f"benchmark {nome}: worker desconhecido {c.get('worker')}")

    juiz = (cfg.get("scorerDefaults") or {}).get("model")
    if juiz != "qwen4-35b-a3b":
        erros.append(f"juiz padrão é {juiz}, esperado qwen4-35b-a3b")

    # nenhum valor de segredo
    for n, linha in enumerate(CFG.read_text(encoding="utf-8").splitlines(), 1):
        if SEGREDO.search(linha.split("#")[0]):
            erros.append(f"linha {n}: parece conter um segredo")
    for n, linha in enumerate(texto_ag.splitlines(), 1):
        if SEGREDO.search(linha.split("#")[0]):
            erros.append(f"agents.yaml linha {n}: parece conter um segredo")

    linhas = len(CFG.read_text(encoding="utf-8").splitlines())
    if linhas + linhas_ag > 350:
        avisos.append(f"{linhas} linhas (meta ~350 somando agents.yaml)")

    for e in erros:
        print("ERRO:", e)
    for a in avisos:
        print("AVISO:", a)
    if erros:
        print(f"FALHOU: {len(erros)} erro(s)"); return 1
    bench = cfg.get("benchmarks") or {}
    print(f"OK: {CFG.name} v{cfg.get('x-versao')} ({linhas} linhas + agents.yaml {linhas_ag}), schemaVersion {cfg.get('schemaVersion')}")
    print(f"  provedores: {' > '.join(ordem)}")
    print(f"  workers: {len(workers)} (foreman: {foremen[0]}) | runners: {', '.join(sorted(runners))}")
    print(f"  etapas: {' -> '.join(stages)}")
    print(f"  scorers: {', '.join(cfg.get('scorers') or {})} | juiz: {juiz}")
    print(f"  padrões: {', '.join(sorted(nomes))}")
    print(f"  roteador: {' > '.join(str(x) for x in escolhidos)}")
    print(f"  benchmarks: {', '.join(bench)} | regras citadas: {len(usadas)} (todas existem em regras.yaml)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
