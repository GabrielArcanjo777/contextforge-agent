---
name: preparar-publicacao
description: Checklist para deixar este repositório (ou um fork dele) público sem vazar chave, dado pessoal ou informação de outros projetos. Use antes de mudar a visibilidade, publicar um pacote ou mostrar o código para alguém de fora.
---

# Preparar publicação

Mudar a visibilidade é decisão humana. Esta skill só prepara e relata.

## 1. Arquivos atuais

```bash
python scripts/check_secrets.py
git ls-files | grep -i -E "\.env$|checkpoint|\.ai-agent|\.db$|\.jsonl$"
```

Os dois têm que voltar vazios (ou `OK`).

## 2. Histórico inteiro

O que já foi commitado continua no histórico mesmo depois de apagado. Rode:

```bash
bash .agents/skills/preparar-publicacao/scripts/varrer-historico.sh
```

Ele procura padrões de chave e termos pessoais em todos os commits. Achou algo real? **Pare e chame uma pessoa**: limpar histórico exige reescrever commits (`git filter-repo`) e `push --force`, que não se desfaz.

## 3. Texto

Procure no README e em `docs/` caminhos da sua máquina (`C:\Users\...`, `D:\...`) e nomes de projetos pessoais.

## Pronto quando

Os três passos estão limpos e o resultado foi relatado a quem decide.
