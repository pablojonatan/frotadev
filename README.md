# Frota

Código e documentação da **frota**: o conjunto de bots e agentes que ajuda o Pablo a planejar, executar e revisar trabalho de software. O núcleo é a **fábrica de software**, que transforma pedidos em cards, executa com modelos baratos, confere com checagens automáticas e entrega cada card ao Pablo com um recibo para aprovar ou devolver.

Este repositório é a parte pública: só código e documentação. Configurações de servidor, dados do quadro, chaves e informações pessoais ficam fora dele.

## Arquitetura em poucas linhas

1. **Planejamento**: um Gem no Gemini escreve o plano como Google Doc. Um Apps Script (`gemini-pipeline/`) detecta o plano e avisa a fábrica por webhook.
2. **Refinamento**: um modelo barato (DeepSeek) quebra o plano em tarefas e dúvidas e cria os cards no quadro (agent-kanban).
3. **Execução**: o worker (`worker/`) pega cards da raia de trabalho, gera a mudança e roda o portão automático (`worker/gate.cjs`).
4. **Revisão**: um modelo de outra família julga o resultado. Só defeitos bloqueantes devolvem o card.
5. **Recibo**: `recibos/` gera um recibo em HTML com o que mudou, o diff, antes e depois, as checagens, a prova no app real, o log de decisões e o que pode quebrar.
6. **Aprovação**: o Pablo revisa pelo quadro ou pela tela de deslize (`swipe/`), aprovando ou devolvendo cada card.

As regras ficam em `fabrica/regras.yaml`, os agentes e padrões em `fabrica/agents.yaml` e a declaração geral em `fabrica/fabrica.yaml`.

## Pastas

- `fabrica/`: definições da fábrica e o verificador `fabrica_check.py`.
- `worker/`: worker, portão automático e script de execução.
- `recibos/`: gerador do recibo em HTML, renderizador e análise "o que pode quebrar".
- `swipe/`: tela de revisão por deslize e os patches aplicados ao agent-kanban 0.12.2. `swing.js` é de terceiros (gajus/swing, BSD-3-Clause); a licença está em `swipe/static/swing.LICENSE` e no cabeçalho do arquivo.
- `scripts/add_card_x.sh`: cria um card de dúvida para o Pablo no quadro, via SSH.
- `gemini-pipeline/`: Apps Script e instruções do Gem Planejador.

## Configuração

Nenhum segredo fica no código. O que depende do ambiente vem de variáveis ou de propriedades:

| Onde | Variável | Para quê |
|---|---|---|
| `scripts/add_card_x.sh` | `VPS_SSH_KEY`, `VPS_HOST`, `VPS_USER` (padrão `root`) | chave SSH e endereço da VPS |
| `recibos/blast_radius.py` | `ADAPTION_API_KEY` ou `ADAPTION_API_KEY_FILE` | chave do modelo barato |
| `recibos/gen_recibo_html.py` | `RECIBOS_DIR`, `RECIBOS_VENV` | pasta de saída e venv com showboat e shot-scraper |
| `worker/worker.py` | `ADAPTION_API_KEY`, `AI_GATEWAY_API_KEY`, `SWITCH_CARD` | chaves dos modelos e card do interruptor |
| `gemini-pipeline/Code.gs` | propriedades do script `WEBHOOK_URL` e `PIPELINE_SECRET` | webhook e segredo |

Os endereços internos aparecem como `<TAILNET_HOST>`.

## Rodar a verificação

Precisa de Python 3 com PyYAML:

```bash
cd fabrica
python3 fabrica_check.py
```

Ele confere a estrutura do `fabrica.yaml` e do `agents.yaml`, a ordem dos provedores, as referências às regras e se não há valor de segredo nos arquivos.

## Licença

Sem licença definida. O `swing.js` mantém a licença BSD-3-Clause original.
