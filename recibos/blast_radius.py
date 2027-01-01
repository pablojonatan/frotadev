#!/usr/bin/env python3
"""Gera a seção 'O que pode quebrar' (blast radius) de um recibo com o modelo barato.
Uso: blast_radius.py <patch> <saida.md> [pasta-do-projeto]
Chave lida de ADAPTION_API_KEY ou do arquivo apontado por ADAPTION_API_KEY_FILE; nunca impressa nem gravada."""
import json, os, sys, urllib.request
from pathlib import Path

patch = Path(sys.argv[1]).read_text(encoding="utf-8")
saida = Path(sys.argv[2])
key = os.environ.get("ADAPTION_API_KEY", "").strip()
if not key and os.environ.get("ADAPTION_API_KEY_FILE"):
    key = Path(os.environ["ADAPTION_API_KEY_FILE"]).read_text().strip()
if not key:
    sys.exit("defina ADAPTION_API_KEY ou ADAPTION_API_KEY_FILE")

sistema = ("Você revisa um diff e lista o que ele pode quebrar ALÉM do que foi pedido. "
           "Responda em português do Brasil, só com 3 a 6 bullets '- ', cada um em uma linha curta: "
           "o que pode quebrar, onde (arquivo) e como conferir. Não invente arquivos que não aparecem no diff. "
           "Não liste o que o diff já diz que faz de propósito, a menos que tenha efeito colateral.")
corpo = {"model": "deepseek-v4.1-flash-1017", "temperature": 0, "reasoning_effort": "low",
         "messages": [{"role": "system", "content": sistema},
                      {"role": "user", "content": "Diff:\n\n" + patch[:60000]}]}
req = urllib.request.Request("https://api.prod.adaptionlabs.ai/api/v1/chat/completions",
                             data=json.dumps(corpo).encode(), method="POST")
req.add_header("Content-Type", "application/json")
req.add_header("Authorization", "Bearer " + key)
with urllib.request.urlopen(req, timeout=300) as r:
    data = json.loads(r.read().decode())
txt = (data["choices"][0]["message"].get("content") or "").replace(key, "[REDACTED]")
bullets = [l.strip() for l in txt.splitlines() if l.strip().startswith(("-", "*"))]
bullets = ["- " + b.lstrip("-* ").strip() for b in bullets][:6]
saida.write_text("\n".join(bullets) + "\n", encoding="utf-8")
u = data.get("usage") or {}
print(f"modelo={data.get('model')} bullets={len(bullets)} tokens={u.get('total_tokens')}")
