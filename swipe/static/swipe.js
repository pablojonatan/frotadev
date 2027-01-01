"use strict";
/* Revisão por deslize (protótipo). Gestos: Swing (gajus/swing, BSD-3-Clause), em /static/swing.js.
   Direita = aprovar (done). Esquerda = recusar: worker -> todo (devolver), owner -> cancelled (cancelar).
   O card #5 (liga/desliga da fábrica) nunca entra e nunca é alterado daqui. */
(function () {
  const BOARD = "demo";
  const PROTEGIDOS = new Set([5]);
  // Base dos recibos: mesmo host da página, porta RECIBOS_PORT (padrão 8766).
  const RECIBO_BASE = location.protocol + "//" + location.hostname + ":" + (document.body.dataset.recibosPort || "8766") + "/card-";
  const recibos = new Set((document.body.dataset.recibos || "").split(",").filter(Boolean).map(Number));

  const $ = (s) => document.querySelector(s);
  const pilha = $("#pilha");
  const comentario = $("#comentario");
  const aviso = $("#aviso");
  let deck = [];
  let atual = null; // { task, el, card }
  let ultimo = null; // última decisão, para desfazer
  let ocupado = false;

  function dizer(msg, erro) {
    aviso.textContent = msg || "";
    aviso.classList.toggle("erro", !!erro);
  }

  async function getJSON(url) {
    const r = await fetch(url, { credentials: "same-origin" });
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }
  async function post(url, body) {
    const r = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const txt = await r.text();
    let data = null;
    try { data = JSON.parse(txt); } catch (e) { data = { error: txt }; }
    if (!r.ok) throw new Error((data && data.error) || "HTTP " + r.status);
    return data;
  }

  const ehOwner = (t) => t.lane === "owner";
  function acaoRecusa(t) {
    return ehOwner(t) ? { status: "cancelled", rotulo: "cancelar", feito: "cancelado" } : { status: "todo", rotulo: "devolver", feito: "devolvido para To do" };
  }
  const elegivel = (t) =>
    t && !PROTEGIDOS.has(Number(t.id)) && t.board === BOARD && t.status !== "backlog" &&
    (t.status === "human" || (t.lane === "owner" && t.status !== "done" && t.status !== "cancelled"));

  async function carregar() {
    const n = await getJSON("/api/needs-me?board=" + BOARD);
    const vistos = new Set();
    const lista = [];
    for (const t of [...(n.human || []), ...(n.owner_todo || [])]) {
      if (!elegivel(t) || vistos.has(t.id)) continue;
      vistos.add(t.id);
      lista.push(t);
    }
    deck = lista;
    mostrar();
  }

  function limparPilha() {
    if (atual && atual.card) { try { atual.card.destroy(); } catch (e) {} }
    atual = null;
    pilha.replaceChildren();
  }

  function montarCard(t, classe) {
    const el = document.createElement("article");
    el.className = "card " + (classe || "");
    el.dataset.id = t.id;
    const topo = document.createElement("div");
    topo.className = "card-topo";
    const num = document.createElement("span");
    num.className = "num";
    num.textContent = "#" + t.id;
    const tipo = document.createElement("span");
    tipo.className = "tipo";
    tipo.textContent = ehOwner(t) ? "pergunta / decisão sua" : "entrega para revisar";
    topo.append(num, tipo);
    const h = document.createElement("h2");
    h.className = "titulo";
    h.textContent = t.title || "";
    const p = document.createElement("div");
    p.className = "previa";
    p.textContent = (t.question || t.description || "").trim();
    const rot = document.createElement("div");
    rot.className = "rotulos";
    const re = document.createElement("span");
    re.className = "rot-nao";
    re.textContent = "← " + acaoRecusa(t).rotulo;
    const rd = document.createElement("span");
    rd.className = "rot-sim";
    rd.textContent = "aprovar →";
    rot.append(re, rd);
    el.append(topo, h, p, rot);
    return el;
  }

  function mostrar() {
    limparPilha();
    $("#contador").textContent = deck.length ? deck.length + (deck.length === 1 ? " card" : " cards") : "";
    if (!deck.length) {
      const v = document.createElement("div");
      v.className = "vazio";
      v.textContent = "Nada esperando por você.";
      pilha.append(v);
      $("#detalhe").hidden = true;
      botoes(false);
      return;
    }
    // de trás para frente: o último anexado fica por cima
    for (let i = Math.min(deck.length - 1, 2); i >= 1; i--) pilha.append(montarCard(deck[i], i === 1 ? "atras" : "atras2"));
    const t = deck[0];
    const el = montarCard(t, "topo-card");
    pilha.append(el);

    const stack = window.Swing.Stack({
      allowedDirections: [window.Swing.Direction.LEFT, window.Swing.Direction.RIGHT],
      isThrowOut: (xOffset, yOffset, element, throwOutConfidence) => Math.abs(xOffset) > element.offsetWidth * 0.35,
    });
    const card = stack.createCard(el);
    atual = { task: t, el, card };
    card.on("dragmove", (e) => {
      el.classList.toggle("indo-dir", e.offset > 20);
      el.classList.toggle("indo-esq", e.offset < -20);
    });
    card.on("throwoutright", () => decidir("aprovar"));
    card.on("throwoutleft", () => decidir("recusar"));
    detalhes(t);
    botoes(true);
    const rec = acaoRecusa(t);
    $("#rot-esq").textContent = rec.rotulo;
  }

  function detalhes(t) {
    $("#detalhe").hidden = false;
    const d = $("#desc");
    const partes = [];
    if (t.question && t.question.trim()) partes.push(t.question.trim());
    const desc = (t.description || "").trim();
    if (desc && desc !== (t.question || "").trim()) partes.push(desc);
    d.textContent = partes.join("\n\n") || "(sem descrição)";
    d.classList.add("fechada");
    $("#btn-desc").setAttribute("aria-expanded", "false");
    $("#desc-seta").textContent = "toque para abrir ▾";
    const a = $("#recibo");
    if (recibos.has(Number(t.id))) {
      a.href = RECIBO_BASE + t.id + "/";
      a.hidden = false;
    } else {
      a.hidden = true;
    }
  }

  function botoes(ativo) {
    const off = !ativo || ocupado;
    $("#btn-esq").disabled = off;
    $("#btn-dir").disabled = off;
    $("#btn-desfazer").disabled = ocupado || !ultimo;
  }

  async function decidir(tipo) {
    if (!atual || ocupado) return;
    const t = atual.task;
    if (PROTEGIDOS.has(Number(t.id))) { dizer("Este card não pode ser alterado aqui.", true); mostrar(); return; }
    ocupado = true;
    botoes(true);
    const nota = comentario.value.trim();
    const rec = acaoRecusa(t);
    const status = tipo === "aprovar" ? "done" : rec.status;
    const prefixo = tipo === "aprovar" ? "[swipe] aprovado" : "[swipe] " + rec.rotulo;
    try {
      // confere o estado atual antes de mexer: se mudou, não decide
      const agora = await getJSON("/api/task/" + t.id);
      if (PROTEGIDOS.has(Number(agora.id)) || agora.status !== t.status || agora.lane !== t.lane) {
        throw new Error("o card #" + t.id + " mudou enquanto isso; recarreguei a pilha");
      }
      await post("/api/update", { id: t.id, status, note: nota ? prefixo + ": " + nota : prefixo });
      ultimo = { id: t.id, antes: t.status, tipo, titulo: t.title };
      deck = deck.filter((x) => x.id !== t.id);
      comentario.value = "";
      ocupado = false;
      mostrar();
      dizer("#" + t.id + " " + (tipo === "aprovar" ? "aprovado" : rec.feito) + (nota ? " com comentário." : "."));
    } catch (e) {
      ocupado = false;
      dizer("Não deu: " + e.message, true);
      try { await carregar(); } catch (e2) { mostrar(); }
    }
  }

  async function desfazer() {
    if (!ultimo || ocupado) return;
    const u = ultimo;
    if (PROTEGIDOS.has(Number(u.id))) return;
    ocupado = true;
    botoes(!!deck.length);
    try {
      await post("/api/update", { id: u.id, status: u.antes, note: "[swipe] decisão desfeita" });
      ultimo = null;
      ocupado = false;
      await carregar();
      dizer("#" + u.id + " voltou para como estava.");
    } catch (e) {
      ocupado = false;
      botoes(!!deck.length);
      dizer("Não deu para desfazer: " + e.message, true);
    }
  }

  $("#btn-desc").addEventListener("click", () => {
    const d = $("#desc");
    const abrir = d.classList.contains("fechada");
    d.classList.toggle("fechada", !abrir);
    $("#btn-desc").setAttribute("aria-expanded", String(abrir));
    $("#desc-seta").textContent = abrir ? "toque para fechar ▴" : "toque para abrir ▾";
  });
  $("#btn-dir").addEventListener("click", () => { if (atual) atual.card.throwOut(atual.el.offsetWidth, 0); });
  $("#btn-esq").addEventListener("click", () => { if (atual) atual.card.throwOut(-atual.el.offsetWidth, 0); });
  $("#btn-desfazer").addEventListener("click", desfazer);

  carregar().catch((e) => dizer("Não consegui carregar os cards: " + e.message, true));
})();
