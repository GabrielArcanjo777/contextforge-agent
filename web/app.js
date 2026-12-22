const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat("pt-BR");
const SLOW_AFTER = 45;

const buttons = document.querySelectorAll("form button");
let worker;
let timer;
let busy = false;

function setReady(ready) {
  for (const button of buttons) button.disabled = !ready;
}

function start() {
  busy = false;
  worker?.terminate();
  clearInterval(timer);
  setReady(false);
  $("status").hidden = false;
  $("status").classList.remove("failed");
  $("status-detail").hidden = true;
  $("retry").hidden = true;
  $("status-text").textContent = "Preparando a demo";

  let seconds = 0;
  const tick = () => {
    $("status-time").textContent = `${seconds} s`;
    if (seconds === SLOW_AFTER) {
      $("status-detail").textContent = "Está demorando mais que o normal. A conexão pode estar lenta.";
      $("status-detail").hidden = false;
      $("retry").hidden = false;
    }
    seconds += 1;
  };
  tick();
  timer = setInterval(tick, 1000);

  worker = new Worker("worker.js", { type: "module" });
  worker.onmessage = ({ data }) => handlers[data.type](data);
  worker.onerror = (event) => handlers["load-error"]({ detail: event.message || "o worker não abriu" });
}

const handlers = {
  loading({ text }) {
    $("status-text").textContent = text;
  },
  "load-error"({ detail }) {
    clearInterval(timer);
    setReady(false);
    $("status").hidden = false;
    $("status").classList.add("failed");
    $("status-time").textContent = "";
    $("status-text").textContent = "Não deu para carregar o Python. Confira a conexão e tente de novo.";
    $("status-detail").textContent = `Detalhe: ${detail}`;
    $("status-detail").hidden = false;
    $("retry").hidden = false;
  },
  ready({ result }) {
    clearInterval(timer);
    $("status").hidden = true;
    setReady(true);
    showSaved(result);
  },
  ask({ result }) {
    busy = false;
    $("answer").hidden = false;
    $("output").textContent = result.error ?? result.output;
    if (result.items) showSaved(result);
  },
  remember({ result }) {
    busy = false;
    $("memory-note").textContent = result.error ?? "Memória guardada. Faça uma pergunta para ver se ela entra.";
    if (!result.error) showSaved(result);
  },
};

function summary({ route, used_tokens, raw_tokens, saved_percent, budget }) {
  const raw = number.format(raw_tokens);
  if (route === "model") {
    return `Foram ${number.format(used_tokens)} tokens para o modelo, com limite de ${number.format(budget)}. Enviar tudo custaria ${raw}: ${number.format(saved_percent)}% a menos.`;
  }
  if (route === "deterministic" || route === "tool") {
    return `Nenhum token foi para o modelo: a resposta saiu direto do projeto. Enviar tudo custaria ${raw}.`;
  }
  return `São ${raw} tokens salvos e nada marcado. Faça uma pergunta para ver o que o agente escolhe.`;
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function showSaved(result) {
  $("estimate-note").hidden = false;
  $("summary").textContent = summary(result);
  $("strip").replaceChildren(...result.items.map((item) => {
    const piece = element("span", item.used ? "used" : "");
    piece.style.flexGrow = item.tokens;
    return piece;
  }));
  $("items").replaceChildren(...result.items.map((item) => {
    const row = element("li", item.used ? "used" : "");
    const text = element("div", "text");
    text.append(element("span", "title", item.title));
    const status = item.reason && `${item.used ? "entrou" : "ficou de fora"}: ${item.reason}`;
    text.append(element("span", "detail", status ? `${item.kind}, ${status}` : item.kind));
    row.append(text, element("span", "tokens", `${number.format(item.tokens)} tokens`));
    return row;
  }));
}

function send(message) {
  if (busy) return;
  busy = true;
  worker.postMessage(message);
}

$("ask").addEventListener("submit", (event) => {
  event.preventDefault();
  if (buttons[0].disabled) return;
  const text = $("question").value.trim();
  if (!text) {
    $("question").focus();
    return;
  }
  send({ action: "ask", text });
});

$("remember").addEventListener("submit", (event) => {
  event.preventDefault();
  if (buttons[1].disabled) return;
  const name = $("memory-name").value.trim();
  const text = $("memory-text").value.trim();
  if (!name || !text) {
    $("memory-note").textContent = "Preencha o nome e o que lembrar.";
    (name ? $("memory-text") : $("memory-name")).focus();
    return;
  }
  send({ action: "remember", name, text });
});

$("retry").addEventListener("click", start);
start();
