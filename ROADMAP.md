# Roadmap

Estado real, conferido no código em 22/dez/2026. "Mínimo" quer dizer que existe e tem teste, mas faz menos do que o nome sugere.

## Feito

- Entidades com ID (`TASK-001`, `DEC-001`, `MEM-...`), SQLite como projeção e JSONL append-only como histórico; `rebuild` reconstrói o banco pelo log.
- Context Compiler com orçamento de tokens: memórias nomeadas primeiro, depois relações, escopo e temperatura (hot/warm/cold).
- Roteador por regras: estado → determinístico, arquivos/Git → ferramenta local, resto → modelo.
- Demo web: o pacote `agent/` rodando no navegador com Pyodide e `MockModel`.
- `MockModel` (sem rede) e adapter OpenAI/OpenRouter compatível.
- Terminal (`shell`) e painel local (`serve`), com `remember` / `recall` / `forget` / `think`.
- Ferramentas locais presas ao diretório do projeto; Git só com comandos de leitura.
- Guarda de segredos (`scripts/check_secrets.py`) e `Redactor` para mascarar chaves.

## Mínimo

- **Cache** invalidado por hash dos arquivos e **`Settings.load`**: prontos e testados, mas o terminal ainda não usa.
- **Indexação** de Python, Java, C#, JavaScript e TypeScript; Tree-sitter só se o extra estiver instalado.
- **GitHub e REST**: cliente simples com escrita bloqueada por padrão. Sem retry, sem validação de schema, sem auditoria de chamadas.
- **OAuth**: gera o desafio PKCE, monta a URL e troca o código. Não guarda, renova nem revoga token.
- **Custo**: escolhe o modelo mais barato que tem a capacidade e cabe no teto.
- **Multiagente**: pipeline planner → executor → verifier → memory writer, fila SQLite idempotente e pool de workers locais.
- **Embeddings**: desligados por padrão; baseline por hash para comparar.
- **CLI**: `create` e `complete` de entidades; editar e relacionar ainda não.

## Não feito

- Modelo em servidor próprio (Ollama) e comando `key` pelo terminal: a sessão guarda a configuração, mas responde com o mock.
- Compactação hierárquica (resumos por tarefa, módulo, versão e projeto).
- Homologação de GitHub e OAuth contra contas reais.
- Workers remotos.
- Medição de economia de tokens fora da demo.

## Fora de escopo

- Treinar modelo próprio.
- Banco vetorial obrigatório.
- Ação destrutiva sem confirmação explícita.
