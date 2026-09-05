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

V2 e V3 incluem indexação multilíngue/Tree-sitter opcional, GitHub, REST, OAuth PKCE, política de custo, memória hierárquica, múltiplos agentes, fila persistente, embeddings opcionais, painel local, governança e avaliações.

Para instalar o backend Tree-sitter opcional:

```bash
pip install -e '.[treesitter]'
```

Integrações reais permanecem desativadas até receberem credenciais e autorização explícita. Os testes não acessam contas externas.
