# Histórico

Tirado do `git log`.

## 05/set/2026

- `36ae9ea` repositório criado.
- `3d0e0b4` versão 3.0.0: entidades, SQLite + JSONL, Context Compiler, roteador, mock, indexação, integrações mínimas, fila, multiagente, painel; corrige fechamento do SQLite no Windows.
- `f035af0` terminal (`shell`), memórias nomeadas (`remember` / `recall` / `forget`), `MemoryPolicy` no compilador e comando `think`.
- `e9fc41d` tutorial do terminal.
- `729191d` provedores OpenRouter e OpenAI via `.env`, `chat/completions`, comando `models`.
- `ecd7790` `scripts/check_secrets.py` + teste.

## 06/set/2026

- Um checkpoint de uso pessoal foi commitado por engano. Em 25/nov/2026 o histórico foi reescrito (`git filter-branch`) para tirar esse commit e caminhos pessoais do README antigo; por isso os hashes acima não batem com clones anteriores a essa data.

## 25/nov/2026 — preparação para ficar público

Demanda [`001-chaves-e-painel-local`](../demandas/001-chaves-e-painel-local/README.md):

- Chave da OpenAI podia ir para o OpenRouter (e o contrário) quando as duas estavam no `.env`. Agora cada host recebe só a sua.
- O painel aceitava POST de qualquer site aberto no navegador; um site malicioso podia trocar o `base_url` e receber a chave e o contexto. Agora exige `application/json` e origem local.
- `load_dotenv_key` não lê mais um `.env` fixo de outra ferramenta.
- 3 testes novos (24 no total).

Também:

- `checkpoints/` removido e ignorado; README sem caminhos e nomes de projetos pessoais.
- `ROADMAP.md` reescrito: separa o que está feito, o que é mínimo e o que não existe.
- CI no GitHub Actions (Python 3.11 e 3.13, testes, guarda de segredos, demo).
- `AGENTS.md`, `docs/`, `demandas/`, `.agents/skills/`.

## 22/dez/2026: compilador e demo no navegador

- O compilador respeita o orçamento, segue a ordem de prioridade documentada e só considera o checkpoint mais recente.
- `think` usava menos contexto que uma pergunta normal; agora são 6000 e 2000 tokens.
- A demo mede o estado antes de rodar. O número antigo (651 → 456) incluía checkpoints criados pela própria demo; o atual é 825 → 452 em um cenário maior.
- Demo web em `web/`, montada por `scripts/build_demo.py` com o `agent/` atual.
- `use <modelo> <base_url>` e `key` funcionam: antes o terminal mostrava o modelo escolhido, mas quem respondia era o mock. Chave do ambiente continua indo só para o host do seu provedor.
- README e ROADMAP deixam de dizer que o terminal usa o cache.

## 22/dez/2026: auditoria

Cada item tem um teste em `tests/test_defeitos.py` que falhava antes.

- **Chaves**: a da OpenAI ia para o endereço de `OPENAI_BASE_URL`; `key` depois de `use openrouter/openai/...` mandava a chave do OpenRouter para a OpenAI; redirecionamento levava a chave para outro host; `GITHUB_TOKEN` ia para qualquer `base_url`; chave do ambiente podia sair por http.
- **`use openai/<modelo> <base_url>`** ignorava o endereço e falava com a OpenAI.
- **Painel**: DNS rebinding lia `/api/state`; corpo inválido derrubava a conexão; `use` e `key` iam para o modelo como pergunta, e a chave ficava no log.
- **Dois processos** no mesmo banco geravam o mesmo ID e um apagava o registro do outro; na fila, os dois pegavam o mesmo job.
- **Log**: U+2028 num texto salvo quebrava o `rebuild`; sem log, o `rebuild` apagava o banco; falha ao gravar o log deixava banco e log diferentes.
- **Memórias** `C++` e `C#` dividiam o mesmo ID, e a segunda apagava a primeira.
- **Orçamento**: a tarefa atual, sozinha, podia passar do limite; `chars_per_token` era ignorado.
- **Terminal**: endereço errado ou resposta que não é JSON encerrava o `shell`; com `OPENAI_MODEL` definido, aparecia esse nome e quem respondia era o mock.
- **CLI**: `analyze` lia arquivo fora do projeto; `verify` saía com 0 mesmo com teste falhando; entrada errada mostrava traceback.
- **Ferramentas**: `git` e indexador saíam da pasta do projeto; uma linha de 3000 espaços prendia o indexador por mais de um minuto; `Redactor` não mascarava JSON.
- **Instalação**: `pip install .` falhava, e o extra `treesitter` instalava uma versão incompatível.
- **`check_secrets.py`** pulava arquivo com acento no nome e não conhecia chave do GitHub.
- 7 testes novos em `tests/test_agent.py` para regras que podiam ser quebradas sem nenhum teste falhar. 77 testes no total.

## 2026-12-22: fonte própria

- **Ficha**, a fonte dos títulos da página, desenhada por `scripts/gerar_fonte.py`: "ficha" é a tradução de token, e cada letra é um bloco cheio aberto só por fendas.

## 23/dez/2026

- Página do NEXUS em `web/nexus/`: rede neural clicável que mostra a ideia do projeto que veio depois deste.
