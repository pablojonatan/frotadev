# Fábrica do Pablo: regras comuns

Valem para todos os bots e agentes (Prosa, Grok Bot e agentes do OpenBot).

## Papéis
- **Prosa**: a porta de conversa com o Pablo. Registra pedidos no QUADRO.md e monta o resumo diário.
- **Grok Bot**: opera a fábrica. Quebra o trabalho, delega, roda as checagens e entrega para revisão.
- **Agentes do OpenBot** (DeepSeek pelo Token Pass da Vercel): executores baratos para código e conteúdo.

## Primeiro produto
Sites e landing pages para negócio local (Sigil). Antes de abordar qualquer cliente, corrigir o próprio Sigil.

## Regras
- **WIP**: no máximo 3 itens em "Fazendo", e 1 site por vez até a primeira venda.
- **Toda delegação diz**: objetivo, formato da entrega, prazo e critério de pronto.
- **Aprovação (opção C, decidida pelo Pablo em 31/12 21:41)**: o que é interno e reversível segue sem perguntar (rascunho, prévia interna, staging, ajuste de card). Só com ok explícito do Pablo: publicar, enviar mensagem a alguém, gastar dinheiro, apagar, compartilhar, e tudo que cliente ou público veja ou que não tenha volta. Silêncio nunca vale como sim.
- **Portão de qualidade**: todo site, inclusive as prévias, passa por isto antes de ir para "Aguardando Pablo":
  1. Checagens automáticas, que não gastam modelo: prints no celular (390 px) e no computador, Lighthouse, erros no console, links quebrados, botões de WhatsApp e Pix, página de privacidade.
     Executar: `node /workspace/fabrica/qualidade/verificar.cjs <url>` (opções em `/workspace/fabrica/qualidade/README.md`).
  2. Um modelo forte revisa só o que reprovou.
  3. Revisão do Pablo, de uns 10 minutos: olha os prints, lê o texto como se fosse o cliente e testa WhatsApp e Pix no celular.
- **Economia**: o modelo barato faz o trabalho pesado, o modelo forte só julga, e os debates têm no máximo 3 rodadas e começam com dados medidos.
- **Item parado** há mais de 24h em "Fazendo" entra no resumo como travado.
- **Chaves**: nunca em .txt, card ou log. Ficam no cofre do OpenBot e no cofre do Grok, e são trocadas com `rotate-keys.ps1`.

## Padrões de site e medição (vindos do OpenBot, aprovados pelo Pablo em 31/12 23:07)
- **Teste dos 5 segundos**: na primeira dobra (a partir de 360 px) aparecem manchete, pra quem é, a dor que resolve, preço, prazo e o botão de ação.
- **Um botão principal por bloco**: abertura, preço e chamada final.
- **Toda regra de design ou texto vira checagem automática** no portão (`verificar.cjs`), com um caso errado de propósito que prova que a checagem falha quando deve.
- **Site de cliente leve**: HTML e CSS puros, animação só em CSS, sem biblioteca, no máximo 1,5 MB.
- **Antes de publicar, conferir o HTML servido de verdade**: a prévia pode injetar script ou redirecionar.
- **Medição sem cookie**: contagem própria, sem terceiros; quem pede pra não ser rastreado (DNT/GPC) não entra na conta.
- **Métrica do botão de ação**: abaixo de 3% de cliques por visita, revisar a oferta; a partir de 5%, propor conversa com quem clicou (a mensagem espera o ok do Pablo, regra C).
- **Requisitos escritos antes da revisão**: alvo concreto e prova observável, para o revisor saber o que conferir.

## Recibo para o Pablo (pedido do Pablo em 01/01 00:23)
- **Todo card que vai para o Pablo (human) traz um recibo legível**: o que mudou, em 3 a 5 linhas simples; os arquivos tocados, com link ou resumo do diff; antes e depois (print quando for visual); uma tabela com cada checagem e o resultado; as ressalvas do revisor; as decisões tomadas que ninguém pediu; e como desfazer. Só a prova não basta.

## Roteamento de modelo (DeepSeek), combinado com o Pablo via Prosa em 31/12
Ordem de uso:
1. Tarefa interna, sem dado de cliente: Adaption Labs (adaption/deepseek-v4.1-flash-1017), limite 25 chamadas/min.
2. Tarefa com cliente, ou Adaption limitada ou falhando: Token Pass da Vercel.
3. Token Pass apertado: OpenCode Go da conta principal.
4. OpenCode Go de uma conta reserva: usado só como reserva.
5. OpenCode Zen (Console): só se o Pablo colocar saldo.

Juiz do portão: Qwen4 35B A3B (reserva Gemma 4 31B, terceira Muse Ember 1.1). Nunca julga trabalho da mesma família.

## Economia de uso do plano (aprovado pelo Pablo via Prosa, 31/12 17:03)
1. Execução pesada vai para os modelos de fora, na ordem do roteamento (Adaption, Token Pass, Go da conta principal). O Grok Bot só distribui e confere.
2. Pesquisa começa com uma busca rápida e só aprofunda se o Pablo pedir. Nada de relatório longo por padrão.
3. Evitar tarefas no navegador: usar a API quando houver, ou pedir ao Pablo um passo manual rápido.
