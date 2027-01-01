# Padrões dos agentes: quando usar cada um

O roteador decide na etapa de refinamento, nesta ordem (a primeira que servir vale):

1. Precisa do ok do Pablo ou é irreversível → **humano-no-loop**
2. É pesquisa → **pesquisa**
3. Passos fixos e conhecidos → **encadeamento**
4. Partes realmente independentes → **paralelo**
5. Passos imprevisíveis, com critério de pronto → **agente-com-ferramentas**
6. Sempre, no fim → **avaliador-otimizador**

| Padrão | Quando usar | Evitar | Exemplo |
|---|---|---|---|
| humano-no-loop | Publicar, enviar, gastar, apagar, ou dúvida só do Pablo | Trabalho interno e reversível | Dúvidas #32–#37, entregas #4, #6–#8 |
| pesquisa | Levantar fatos ou comparar opções | Resposta já está nos arquivos; exige navegador com login | "Faz sentido adotar a Open Factory Spec?" |
| encadeamento | Passos fixos, cada um mais fácil que o todo | Passos dependem do que surge no caminho | Plano do Gemini → Doc → webhook → cards |
| paralelo | Partes independentes ou tentativas para comparar | Partes dependentes ou no mesmo arquivo | Recibos #4, #6, #7, #8 separados |
| agente-com-ferramentas | Problema aberto, passos imprevisíveis | Existe caminho fixo; navegador havendo API | Corrigir o gerador de recibos HTML |
| avaliador-otimizador | Critério de pronto claro e revisão que melhora | Sem critério verificável | Worker gera regras.yaml, gate confere |

Limites: modelo mais barato primeiro (Adaption); pesquisa com 1 busca, aprofunda só se o Pablo pedir; revisor devolve no máximo 2 vezes; após 3 rodadas, mudar de abordagem; paralelo até 3 partes.

Detalhes em `agents.yaml` (`x-padroes`).
