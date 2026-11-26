# Entregáveis

| Arquivo | Mudança |
|---|---|
| `agent/providers.py` | `key_env_for(base_url)`; Authorization só quando há chave; sem `.env` fixo de outra ferramenta |
| `agent/dashboard.py` | `_same_origin()` antes de todo POST; trocar `base_url` zera a chave |
| `tests/test_agent.py` | 3 testes, um por problema |

Commit: `sec: chave so vai para o proprio provedor e painel bloqueia post de outro site`.

## Verificação

- `python -m unittest discover -s tests -v` → 24 testes OK
- `python scripts/check_secrets.py` → OK
