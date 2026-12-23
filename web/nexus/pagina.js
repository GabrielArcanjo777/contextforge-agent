// Projeto de exemplo da página. No aplicativo, os pontos são as anotações da pessoa.
const NOTAS = {
  pix: "Pix com 50% de sinal", sinal: "O resto na entrega", mei: "Nota pelo MEI",
  prazo: "3 dias de antecedência", frete: "Entrega até 5 km", zap: "Avisar no WhatsApp",
  cor: "Rosa queimado", foto: "Foto dos bolos", site: "Site em Next.js",
  natal: "Cardápio de Natal", data: "Recusar data passada",
};
const IAS = [{ id: "claude", tipo: "ia", nome: "Claude" }, { id: "chatgpt", tipo: "ia", nome: "ChatGPT" }];
const tela = document.getElementById("rede");
const botoes = [...document.querySelectorAll("#perguntas button")];
const larga = matchMedia("(min-width: 60rem)");

// Em tela larga o texto ocupa a esquerda, então a rede fica no espaço que sobra.
const margem = () => larga.matches ? { cima: 100, baixo: 90, esquerda: Math.min(innerWidth * .47, 780), direita: 50 } : { cima: 64, baixo: 44, esquerda: 16, direita: 16 };
const rede = new Rede(tela, {
  nos: [...Object.entries(NOTAS).map(([id, nome]) => ({ id, nome, tipo: "nota" })), ...IAS],
  margem: margem(),
  aoClicar: (no) => { marcar(null); rede.disparar(no); },
});
addEventListener("resize", () => { rede.margem = margem(); rede.medir(); });

function marcar(botao) {
  for (const b of botoes) b.setAttribute("aria-pressed", String(b === botao));
}
let vez = 0;
for (const botao of botoes) {
  botao.onclick = () => {
    const [uma, outra] = vez++ % 2 ? ["chatgpt", "claude"] : ["claude", "chatgpt"], agora = rede.agora();
    marcar(botao);
    rede.sinais = [];
    rede.passar(uma, outra, rede.perguntar(botao.dataset.notas.split(" "), uma, agora, 4) + .5, 3);
    rede.proxima = agora + 9;
  };
}
rede.contar(botoes.map((b) => b.dataset.notas.split(" "))).ligar();
