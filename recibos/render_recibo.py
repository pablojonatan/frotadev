import re, html
from pathlib import Path
def render(demo, out, titulo):
    txt = Path(demo).read_text(encoding="utf-8")
    # Showboat grava o comando de cada imagem num bloco ```bash {image}; o markdown nao entende e quebra a pagina.
    txt = re.sub(r"^```[a-z]* \{image\}\n.*?\n```\n?", "", txt, flags=re.S | re.M)
    demo_txt = txt
    import markdown
    body = markdown.markdown(demo_txt, extensions=["tables", "fenced_code"])
    body = body.replace("<table>", '<div class="tw"><table>').replace("</table>", "</table></div>")
    css = """body{font:16px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;margin:0 auto;max-width:860px;padding:14px;color:#111827;background:#fff}
    h1{font-size:1.35em;line-height:1.25} h2{font-size:1.15em;margin-top:1.6em;border-bottom:2px solid #e5e7eb;padding-bottom:4px} h3{font-size:1em}
    img{max-width:100%;height:auto;border:1px solid #e5e7eb;border-radius:8px;margin:6px 0}
    pre{background:#0f172a;color:#e2e8f0;padding:10px;border-radius:8px;white-space:pre-wrap;word-break:break-word;font-size:12.5px}
    code{font-size:.9em;word-break:break-word} .tw{overflow-x:auto} table{border-collapse:collapse;font-size:14px;min-width:100%}
    th,td{border:1px solid #e5e7eb;padding:6px 8px;text-align:left;vertical-align:top} th{background:#f3f4f6} a{color:#2563eb}"""
    body = body.replace("<td>OK</td>", '<td style="color:#15803d;font-weight:700">OK</td>').replace("<td>FALHOU</td>", '<td style="color:#b91c1c;font-weight:700">FALHOU</td>')
    (out / "index.html").write_text(f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{html.escape(titulo)}</title><style>{css}</style></head><body>{body}</body></html>', encoding="utf-8")

if __name__ == "__main__":
    import sys
    render(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
