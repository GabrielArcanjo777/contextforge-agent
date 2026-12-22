# Decisões

## D-001 — SQLite + JSONL em vez de banco vetorial

**Por quê:** estado de projeto (tarefas, decisões, bugs) é estruturado. Relação explícita e escopo selecionam melhor e mais barato que similaridade de embedding. O JSONL append-only permite reconstruir o banco e auditar o que mudou.

**Consequência:** embeddings ficam opcionais e desligados; só entram se uma medição mostrar ganho.

## D-002 — Regra decide a rota antes do modelo

**Por quê:** "quais tarefas estão abertas?" não precisa de LLM. Responder do banco é grátis, instantâneo e não alucina.

## D-003 — Memórias nomeadas entram primeiro no contexto

**Por quê:** o que o usuário registrou de propósito (`remember stack: ...`) é o que ele espera que o agente nunca esqueça. O resto disputa o orçamento por relação e temperatura.

## D-004 — Sem dependências obrigatórias

**Por quê:** `urllib` e `sqlite3` da biblioteca padrão bastam. Menos dependência é menos superfície de ataque e instalação sem atrito.

## D-005 — Cada chave só vai para o host do seu provedor

**Por quê:** o adapter usava a primeira chave que achasse. Com OpenAI e OpenRouter no `.env`, a chave de um provedor era enviada ao outro — um vazamento de credencial para terceiro.

**Consequência:** `key_env_for(base_url)` mapeia host → variável. Host desconhecido (Ollama, proxy) só usa chave passada explicitamente.

## D-006 — O painel local trata o navegador como hostil

**Por quê:** servidor em `127.0.0.1` não é privado: qualquer página aberta pode mandar POST para ele. Um `text/plain` não dispara preflight de CORS.

**Consequência:** POST exige `Content-Type: application/json` (força preflight, que o servidor não responde) e `Origin` local quando presente. GET não manda `Origin`, então todo pedido também precisa ter `Host` local; sem isso, um site com DNS apontado para `127.0.0.1` lia o estado do projeto.

## D-007 — Documentação só afirma o que o código faz

**Por quê:** o ROADMAP listava OAuth com renovação de token, REST com retry e compactação hierárquica como implementados. Não eram. Numa entrevista, uma afirmação falsa derruba as verdadeiras.
