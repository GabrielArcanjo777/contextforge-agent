# Histórico

Tirado do `git log`.

## 05/set/2026

- `36ae9ea` repositório criado.
- `3d0e0b4` versão 3.0.0: entidades, SQLite + JSONL, Context Compiler, roteador, mock, indexação, integrações mínimas, fila, multiagente, painel; corrige fechamento do SQLite no Windows.
- `f035af0` terminal (`shell`), memórias nomeadas (`remember` / `recall` / `forget`), `MemoryPolicy` no compilador e comando `think`.
- `081d7ef` tutorial do terminal.
- `8f24b11` provedores OpenRouter e OpenAI via `.env`, `chat/completions`, comando `models`.
- `fb86ce5` `scripts/check_secrets.py` + teste.

## 06/set/2026

- `9fbbfae` checkpoint de uso pessoal commitado por engano (removido em nov/2026).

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
