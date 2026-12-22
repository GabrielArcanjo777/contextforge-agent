# ContextForge Agent

Runtime local em Python que dá **memória persistente** a um agente de IA e, a cada pergunta, monta **só o contexto relevante** antes de chamar o modelo.

Projeto de estudo sobre como agentes funcionam por dentro: memória, seleção de contexto, roteamento e custo. Sem dependências obrigatórias — só biblioteca padrão.

## O problema

Um agente de IA esquece tudo quando a sessão fecha. O jeito ingênuo de resolver é reenviar o histórico inteiro a cada pergunta: fica caro, lento e o modelo se perde no meio de informação irrelevante.

O ContextForge guarda o estado do projeto (tarefas, decisões, bugs, fatos, memórias) num banco local e, a cada pergunta, escolhe o que cabe no orçamento de tokens.

## Como funciona

```text
pergunta
   │
   ▼
roteador por regras ──► "listar tarefas"        → responde do SQLite (sem modelo)
   │                    "buscar arquivo"        → lista os arquivos do projeto (sem modelo)
   │ resto
   ▼
Context Compiler (orçamento de tokens)
   1. memórias nomeadas (remember)  — sempre entram
   2. entidades ligadas à tarefa
   3. mesmo escopo
   4. temperatura: hot > warm > cold
   │
   ▼
modelo (mock local, OpenAI, OpenRouter ou Ollama)
   │
   ▼
resposta + evento no JSONL + checkpoint
```

- **SQLite** guarda o estado consultável; **JSONL append-only** guarda o histórico. `python -m agent rebuild` reconstrói o banco a partir do log.
- Cache de resultados invalidado pelo hash dos arquivos de que dependem.
- Detalhes em [`ARCHITECTURE.md`](ARCHITECTURE.md); o que existe de verdade (e o que é mínimo) em [`ROADMAP.md`](ROADMAP.md).

## Como rodar

Python 3.11+. Nada para instalar.

```bash
python -m agent demo                      # cenário de exemplo, modelo mock
python -m unittest discover -s tests -v   # 26 testes, sem rede
python -m agent shell --workspace <pasta-do-seu-projeto>
```

No terminal (`root@contextforge:~#`):

| Comando | O que faz |
|---|---|
| `remember <nome>: <texto>` | guarda uma memória que sempre entra no contexto |
| `recall [texto]` / `forget <nome>` | lista / arquiva memórias |
| `tasks` / `state` | mostra o estado salvo do projeto |
| `think <pergunta>` | contexto maior (6000 tokens) e modelo de `OPENAI_THINK_MODEL`, se definido |
| `use <modelo> [base_url]` | troca o modelo; padrão `mock`. Ex.: `use llama3.1 http://127.0.0.1:11434/v1` (Ollama) |
| `use openrouter/<modelo>` | usa o OpenRouter com `OPENROUTER_API_KEY` do `.env` |
| `key <api_key>` | define a chave para o host atual |
| qualquer outro texto | vai para o roteador: palavras como `estado`/`tarefas` respondem do banco, `arquivo`/`git` listam arquivos, o resto vai ao modelo com o contexto compilado |

Fora do terminal: `python -m agent create --kind task --title "..."` e `python -m agent complete --id TASK-001`.

Painel no navegador: `python -m agent serve --workspace <pasta>` → `http://127.0.0.1:8766`.

## Resultado medido

Na demo (`python -m agent demo`): **651 → 456 tokens, 30% menos**. É um cenário pequeno e sintético; a economia em projeto real não foi medida.

## Segurança

- Cada chave só vai para o host do seu provedor (`OPENAI_API_KEY` → `api.openai.com`, `OPENROUTER_API_KEY` → `openrouter.ai`). Outro host só recebe chave passada com `key`.
- O painel recusa POST de outro site aberto no navegador (exige `application/json` e origem local).
- Ferramentas presas ao diretório do projeto; Git só com comandos de leitura; escrita em GitHub/REST desligada por padrão.
- `scripts/check_secrets.py` roda no CI e falha se aparecer chave nos arquivos rastreados.

Os dois primeiros itens são correções da [demanda 001](demandas/001-chaves-e-painel-local/README.md).

## Limitações

- Economia de tokens medida só na demo.
- GitHub, OAuth e REST são clientes mínimos: sem retry, sem renovação de token, nunca testados contra contas reais.
- Estimativa de tokens por caracteres, não por tokenizador do modelo.
- Painel sem autenticação: feito para uso local, em `127.0.0.1`.

## O que eu aprendi

- **Contexto é escolha, não acúmulo.** Mandar tudo para o modelo é o jeito mais caro de ter respostas piores. Relação explícita e escopo selecionam melhor que "os últimos N mensagens".
- **Nem toda pergunta precisa de LLM.** Um roteador por regras responde o estado e lista arquivos de graça, sem alucinar. Ele compara palavras inteiras: comparando pedaço de texto, "digitar" caía na rota do `git`.
- **Log append-only salva.** Com o histórico em JSONL, o banco vira descartável: dá para reconstruir e auditar.
- **`127.0.0.1` não é privado.** Qualquer página aberta no navegador consegue mandar POST para um servidor local. Precisei entender CORS e "requisição simples" para fechar isso.
- **Chave de API tem destino.** Usar "a primeira chave que achar" mandava a chave de um provedor para outro.
- **Documentação também tem bug.** O roadmap dizia que coisas estavam prontas e não estavam; corrigi para separar feito, mínimo e não feito.

## Estrutura

```text
agent/            runtime (storage, state, context, runtime, providers, dashboard, ...)
tests/            testes unitários, sem rede
scripts/          check_secrets.py
AGENTS.md         regras para quem (pessoa ou agente) for mexer no código
docs/             histórico, decisões, referências, como foi feito
demandas/         correções grandes com especificação, evidência e entrega
.agents/skills/   verificar, preparar-publicacao
```

## Licença

[MIT](LICENSE).
