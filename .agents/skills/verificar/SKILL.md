---
name: verificar
description: Roda a mesma checagem do CI (testes, guarda de segredos, demo). Use antes de qualquer commit ou PR neste repositório, e sempre que mexer em provedor de modelo, painel ou armazenamento.
---

# Verificar

```bash
bash .agents/skills/verificar/scripts/verificar.sh
```

Roda, e para no primeiro erro:

1. `python -m unittest discover -s tests -v` — nenhum teste usa rede ou conta real; se precisar, o teste está errado.
2. `python scripts/check_secrets.py` — varre só os arquivos rastreados pelo git.
3. `python -m agent demo` — prova que o fluxo inteiro (estado → compilador → modelo mock) ainda funciona.

**Pronto quando** termina com `OK: tudo verde`.
