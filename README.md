# ContextForge Agent

Runtime local para agentes de IA com memória persistente, continuidade entre sessões e compilação econômica de contexto.

**Versão atual: 3.0.0**

## Executar

```bash
python -m agent demo
python -m agent demo-advanced
python -m unittest discover -s tests
python -m agent init --workspace /caminho/do/projeto
python -m agent state --workspace /caminho/do/projeto
python -m agent analyze --workspace /caminho/do/projeto --path arquivo.py
python -m agent verify --workspace /caminho/do/projeto
python -m agent serve --workspace /caminho/do/projeto --port 8766
```

## Princípios

- SQLite guarda o estado consultável.
- JSONL append-only mantém o histórico reconstruível.
- Entidades usam IDs como `TASK-001`, `DEC-001` e `CHK-001`.
- O Context Compiler seleciona primeiro relações explícitas, escopo e tipo.
- O roteador evita o modelo em consultas determinísticas e operações locais.
- Cache é invalidado por hashes dos arquivos dependentes.
- O banco pode ser reconstruído pelo log com `python -m agent rebuild`.
- O adapter real `OpenAICompatibleProvider` usa `OPENAI_API_KEY`, `OPENAI_MODEL` opcional e a Responses API. O padrão econômico é `gpt-5.6-luna`.

Referências do adapter: [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create/) e [modelos atuais](https://developers.openai.com/api/docs/models).

Consulte `ARCHITECTURE.md` e os documentos em `docs/`.

## Tutorial rápido (terminal estilo Kali)

O modo principal de uso é o **terminal de console** (não é navegador):

```bash
cd <pasta-do-contextforge>
python -m agent shell --workspace <pasta-do-seu-projeto>
```

Você verá o prompt `root@contextforge:~#`. Comandos:

| Comando | O que faz |
|---|---|
| `help` | Lista os comandos |
| `tasks` / `state` | Mostra tarefas / todas as entidades do projeto (memória persistente) |
| `remember <nome>: <texto>` | Guarda memória nomeada (ex.: `remember stack: FastAPI + Next.js`). Mesmo nome = atualiza. Memórias nomeadas **sempre entram no contexto** compilado |
| `recall [texto]` | Lista memórias ativas (filtro opcional) |
| `forget <nome>` | Arquiva memória (sai do contexto; reversível — fica no log) |
| `think <pergunta>` | Modo profundo: contexto de 6000 tokens + modelo forte (se `OPENAI_THINK_MODEL` definido). Use para decisões difíceis |
| `use <modelo> [base_url]` | Troca o modelo. Padrão `mock` (local, grátis). Para Ollama local: `use llama3.1 http://127.0.0.1:11434/v1` |
| `key <api_key>` | Define a chave do provedor real (OpenAI ou compatível) |
| qualquer outro texto | Vira tarefa do agente: o roteador decide (estado=determinístico, arquivos=tool, resto=modelo) e o Context Compiler manda só o contexto relevante |
| `exit` | Sai |

### Como a economia de tokens funciona

1. Tudo que você faz vira entidades (TASK/DEC/BUG/FACT/CHK/MEM) no SQLite + log JSONL do workspace (`.ai-agent/`).
2. A cada pergunta, o Context Compiler seleciona **só o relevante**: memórias nomeadas (MEM-) primeiro, depois entidades relacionadas à tarefa, mesmo escopo, e por temperatura (hot > warm > cold). O resto é omitido.
3. Entidades arquivadas (`forget`) nunca entram. Cache de resultados é invalidado automaticamente quando os arquivos dependentes mudam (hash).
4. Resultado típico do `demo`: **~30% de economia**; quanto mais memória acumulada, maior a economia relativa (o contexto bruto cresce, o compilado fica estável).

### Fluxo recomendado

```bash
# 1. abra o terminal do agente apontando para o projeto
python -m agent shell --workspace <pasta-do-seu-projeto>

# 2. registre o contexto-chave uma vez
root@contextforge:~# remember stack: FastAPI + Next.js
root@contextforge:~# remember objetivo: descreva aqui o objetivo do projeto

# 3. trabalhe normalmente; perguntas grandes usam think
root@contextforge:~# think como corrigir a condicao de corrida da fila

# 4. ao fechar o PC, o estado persiste; ao voltar, continue com
root@contextforge:~# tasks
```

### Erros comuns

- `Defina OPENAI_API_KEY`: você escolheu um modelo real sem chave. Use `key <sua_chave>` ou volte para `use mock`.
- Respostas dizem `MOCK_OK`: modelo mock ativo — é simulação local grátis, não uma IA real.
- O terminal não abre: rode de dentro de `<pasta-do-contextforge>` (ou use `PYTHONPATH=<pasta>`).

V2 e V3 incluem indexação multilíngue/Tree-sitter opcional, GitHub, REST, OAuth PKCE, política de custo, memória hierárquica, múltiplos agentes, fila persistente, embeddings opcionais, painel local, governança e avaliações.

Para instalar o backend Tree-sitter opcional:

```bash
pip install -e '.[treesitter]'
```

Integrações reais permanecem desativadas até receberem credenciais e autorização explícita. Os testes não acessam contas externas.
