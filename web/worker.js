// Roda o Python fora da tela principal, para a página não travar enquanto ele carrega.
const PYODIDE = "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/";
const PROJECT = "/home/pyodide/projeto";

let demo;

async function load() {
  postMessage({ type: "loading", text: "Baixando o Python para o navegador, até 13 MB na primeira vez" });
  const { loadPyodide } = await import(PYODIDE + "pyodide.mjs");
  const python = await loadPyodide({ indexURL: PYODIDE });

  postMessage({ type: "loading", text: "Abrindo o pacote agent" });
  const response = await fetch("agent.zip");
  if (!response.ok) throw new Error(`agent.zip respondeu ${response.status}`);
  python.unpackArchive(await response.arrayBuffer(), "zip", { extractDir: PROJECT });
  python.runPython(`import sys; sys.path.insert(0, "${PROJECT}")`);
  demo = python.pyimport("bridge").Demo(PROJECT);
  postMessage({ type: "ready", result: JSON.parse(demo.overview()) });
}

const loaded = load().catch((error) => {
  postMessage({ type: "load-error", detail: String(error.message || error) });
});

onmessage = async ({ data }) => {
  await loaded;
  try {
    const answer = data.action === "remember" ? demo.remember(data.name, data.text) : demo.ask(data.text);
    postMessage({ type: data.action, result: JSON.parse(answer) });
  } catch (error) {
    const lines = String(error.message || error).trim().split("\n");
    postMessage({ type: data.action, result: { error: `O Python parou com um erro: ${lines.at(-1)}` } });
  }
};
