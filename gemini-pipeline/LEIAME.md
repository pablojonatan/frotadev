# Pipeline Gemini → Grok Bot

1. Crie no app Gemini um Gem chamado **Planejador** e copie as instruções de \`gem-instrucoes.md\`.
2. Entre em [Google Apps Script](https://script.google.com) com a conta em que você exporta os documentos do Gemini. Crie um **Novo projeto**.
3. Apague o conteúdo inicial e cole o conteúdo de \`Code.gs\`.
4. Em **Configurações do projeto → Propriedades do script**, crie \`WEBHOOK_URL\` com a URL HTTPS do webhook e \`PIPELINE_SECRET\` com o segredo compartilhado. O segredo vai no cabeçalho \`Authorization: Bearer\`. Não compartilhe o projeto do Apps Script, pois ele guarda esses valores.
5. Na barra lateral, ao lado de **Serviços**, clique em **+**, escolha **Google Drive API**, versão **v3**, mantenha o identificador **Drive** e clique em **Adicionar**. Salve o projeto.
6. Selecione a função **instalarGatilho** e clique em **Executar**. Autorize o acesso ao Drive, aos documentos e aos serviços externos. Isso é feito uma vez; executar de novo substitui o gatilho, sem duplicá-lo.
7. Faça um teste: peça um plano ao Gem, revise e use **Exportar para o Google Docs**. Em cerca de 10 a 20 minutos, o documento deve aparecer em **Meu Drive/Fábrica/Planos**.
8. Veja o resultado e os erros na aba **Execuções**. Para parar, execute **removerGatilho** ou remova o acionador na aba **Acionadores**.

## Como funciona

- O script verifica a cada 10 minutos e consome apenas a cota do Apps Script enquanto não encontra planos. Só procura documentos seus, criados depois da instalação.
- Envia somente documentos com \`GEMINI-PLANO-V1\` no início e um título \`PLANO - ...\`, seja no nome do arquivo ou na segunda linha do documento. Se o Gemini der outro nome ao arquivo, o script corrige usando a segunda linha.
- O aviso por e-mail do compartilhamento fica desativado, porque o webhook já avisa o bot.
- Em caso de falha, o plano não é marcado como enviado e o script tenta de novo na próxima execução. Depois do sucesso, registra o envio nas propriedades do script e na descrição do arquivo. Editar um documento já enviado não o reenvia: para uma nova versão, exporte um novo documento.
- Se o webhook receber o aviso mas a resposta se perder, pode haver reenvio. A rotina do Grok Bot deve ignorar \`fileId\` já processados e conferir o segredo do cabeçalho.
- O bot recebe acesso de **leitor**. Para marcar o documento como concluído, ele precisa editar pela conexão do Google Drive da própria conta do Pablo; caso contrário, altere \`role: 'reader'\` para \`role: 'writer'\` ou faça o bot registrar a conclusão em outro lugar.
- O marcador identifica planos, mas não prova que foram criados pelo Gemini. Qualquer documento seu com o mesmo marcador e título será enviado.
- Este script ainda não foi executado em uma conta Google; faça o teste inicial com um plano sem dados sensíveis.
