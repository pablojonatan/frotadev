// Requer o serviço avançado Google Drive API (v3).
// A URL do webhook fica em Propriedades do script, chave WEBHOOK_URL (nunca no código).
function webhookUrl() { return PropertiesService.getScriptProperties().getProperty('WEBHOOK_URL') || ''; }
// O segredo fica em Propriedades do script, chave PIPELINE_SECRET (nunca no código).
function segredo() { return PropertiesService.getScriptProperties().getProperty('PIPELINE_SECRET') || ''; }
const MARCADOR = 'GEMINI-PLANO-V1';
const PREFIXO = 'PLANO - ';

function validarConfiguracao() {
  if (!webhookUrl().startsWith('https://') || !segredo()) {
    throw new Error('Configure WEBHOOK_URL e a propriedade de script PIPELINE_SECRET.');
  }
}

function instalarGatilho() {
  validarConfiguracao();
  const props = PropertiesService.getScriptProperties();
  if (!props.getProperty('installedAt')) {
    props.setProperty('installedAt', new Date().toISOString());
  }
  Drive.Files.list({ pageSize: 1, fields: 'files(id)' });
  pastaDestino();
  removerGatilho();
  ScriptApp.newTrigger('verificarPlanos').timeBased().everyMinutes(10).create();
  console.log('Gatilho instalado: a cada 10 minutos. Valem os documentos criados a partir da primeira instalação.');
}

function removerGatilho() {
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === 'verificarPlanos')
    .forEach(t => ScriptApp.deleteTrigger(t));
}

function pastaDestino() {
  function obter(pai, nome) {
    const it = pai.getFoldersByName(nome);
    return it.hasNext() ? it.next() : pai.createFolder(nome);
  }
  return obter(obter(DriveApp.getRootFolder(), 'Fábrica'), 'Planos');
}

function lerPlano(id, nome) {
  const limpar = l => l.replace(/[\uFEFF\u200B]/g, '').trim()
    .replace(/^#+\s*/, '').replace(/\\([*_`#])/g, '$1')
    .replace(/^[\x60*_\s]+|[\x60*_\s]+$/g, '').trim();
  const inicio = DocumentApp.openById(id).getBody().getText()
    .split(/\r?\n/).map(limpar).filter(Boolean).slice(0, 5);

  // O marcador pode vir sozinho, grudado no título ou dentro de um cabeçalho.
  const linhaMarcador = inicio.find(l => l.includes(MARCADOR));
  if (!linhaMarcador) return null;
  if (nome.startsWith(PREFIXO)) return nome;

  for (const l of inicio) {
    const m = l.match(/T[íi]tulo:\s*(PLANO - .+)$/i);
    if (m) return m[1].replace(/[*_\x60]/g, '').trim();
  }

  // Sem título no formato: monta "PLANO - <assunto> - AAAA-MM-DD" a partir do cabeçalho ou do nome.
  let assunto = linhaMarcador.split(MARCADOR)[1] || '';
  assunto = assunto.replace(/^[\s:\-–—]+/, '').replace(/[*_\x60]/g, '').trim();
  if (!/[A-Za-zÀ-ú0-9]{3,}/.test(assunto)) assunto = '';
  if (!assunto) assunto = nome.replace(MARCADOR, '').replace(/^[\s:\-–—]+/, '').trim() || 'sem-titulo';
  const data = Utilities.formatDate(new Date(), 'America/Sao_Paulo', 'yyyy-MM-dd');
  return PREFIXO + assunto.slice(0, 80) + ' - ' + data;
}

function verificarPlanos() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) {
    console.log('Outra verificação em andamento.');
    return;
  }

  try {
    validarConfiguracao();
    const props = PropertiesService.getScriptProperties();
    const installedAt = props.getProperty('installedAt');
    if (!installedAt) throw new Error('Execute instalarGatilho primeiro.');

    const inicioExecucao = Date.now();
    const anterior = Date.parse(props.getProperty('scanFrom') || installedAt);
    // Sobreposição para compensar atrasos de indexação do Drive.
    const desde = new Date(Math.max(Date.parse(installedAt), anterior - 10 * 60 * 1000)).toISOString();
    const q = "mimeType = 'application/vnd.google-apps.document' and trashed = false and 'me' in owners"
      + " and createdTime >= '" + installedAt + "' and modifiedTime >= '" + desde + "'";

    let pageToken;
    let pendente = false;
    let enviados = 0;
    let destino = null;

    do {
      const res = Drive.Files.list({
        q: q,
        fields: 'nextPageToken,files(id,name,webViewLink,createdTime,modifiedTime)',
        pageSize: 100,
        orderBy: 'modifiedTime',
        spaces: 'drive',
        ...(pageToken ? { pageToken: pageToken } : {})
      });

      for (const f of (res.files || [])) {
        const chave = 'sent_' + f.id;
        if (props.getProperty(chave)) continue;

        try {
          // Aguarda a exportação terminar e limita execuções longas.
          if (Date.now() - Date.parse(f.modifiedTime) < 60 * 1000
              || enviados >= 10
              || Date.now() - inicioExecucao > 4 * 60 * 1000) {
            pendente = true;
            continue;
          }

          const titulo = lerPlano(f.id, f.name);
          if (!titulo) continue;

          const file = DriveApp.getFileById(f.id);
          const descricao = file.getDescription() || '';
          if (descricao.includes('[pipeline] ENVIADO')) {
            props.setProperty(chave, 'enviado');
            continue;
          }

          if (f.name !== titulo) file.setName(titulo);
          if (!destino) destino = pastaDestino();
          file.moveTo(destino);

          // Sem compartilhar: o Grok Bot lê o Drive do Pablo pelo conector.

          const resp = UrlFetchApp.fetch(webhookUrl(), {
            method: 'post',
            contentType: 'application/json',
            headers: { 'Authorization': 'Bearer ' + segredo() },
            payload: JSON.stringify({
              fileId: f.id,
              title: titulo,
              url: f.webViewLink || file.getUrl(),
              createdTime: f.createdTime
            }),
            muteHttpExceptions: true,
            followRedirects: false
          });

          const status = resp.getResponseCode();
          if (status < 200 || status >= 300) {
            throw new Error('Webhook respondeu HTTP ' + status);
          }

          props.setProperty(chave, new Date().toISOString());
          enviados++;
          console.log('Plano enviado: ' + titulo + ' (' + f.id + ')');

          try {
            file.setDescription((descricao ? descricao + '\n' : '')
              + '[pipeline] ENVIADO ' + new Date().toISOString());
          } catch (e) {
            console.warn('Plano enviado, mas não foi possível atualizar a descrição: ' + f.id + ': ' + e);
          }
        } catch (e) {
          pendente = true;
          console.error('Falha no documento ' + f.id + ': ' + e);
        }
      }
      pageToken = res.nextPageToken;
    } while (pageToken && Date.now() - inicioExecucao < 4 * 60 * 1000);

    if (pageToken) pendente = true;
    if (!pendente) props.setProperty('scanFrom', new Date(inicioExecucao).toISOString());
    console.log('Verificação concluída. Enviados: ' + enviados + (pendente ? '. Há pendências para a próxima execução.' : '.'));
  } catch (e) {
    console.error('Erro na verificação: ' + e);
    throw e;
  } finally {
    lock.releaseLock();
  }
}
