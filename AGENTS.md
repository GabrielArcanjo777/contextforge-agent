# AGENTS.md

> Leia antes de alterar qualquer arquivo.

## Contexto

**O que é:** runtime local em Python (sem dependências obrigatórias) que dá memória persistente a um agente de IA e monta, a cada pergunta, só o contexto relevante para economizar tokens.

**Regra cardinal:** nenhuma chave de API sai da máquina para um host que não seja o do próprio provedor, e nada externo (rede, escrita em GitHub/REST) acontece sem opt-in explícito.

**Estado:** projeto de estudo. Funciona localmente com o `MockModel`; provedores reais são opcionais.

## Pode

- corrigir bugs, ampliar testes, refatorar módulos isolados
- atualizar documentação e este arquivo
- propor mudanças grandes em `demandas/`

## Não pode

- commitar `.env`, chave, token ou dado pessoal (rode `python scripts/check_secrets.py`)
- fazer teste depender de rede ou de conta real
- afrouxar `allow_writes`, `PermissionPolicy`, o bloqueio de origem do painel ou o roteamento de chaves por host
- versionar `checkpoints/` ou `.ai-agent/` (são memória local de uso, com dados de outros projetos)

## Escala para humano quando

- a mudança toca chave de API, provedor de modelo ou o painel HTTP
- entra dependência nova
- algo vai ser enviado para fora da máquina

## Pronto

`python -m unittest discover -s tests -v`, `python scripts/check_secrets.py` e `python -m agent demo` sem erro (skill [`verificar`](.agents/skills/verificar/SKILL.md)), teste novo para comportamento novo e uma linha em `docs/historico.md`.

## Onde está cada coisa

| Preciso de | Vá para |
|---|---|
| Visão geral e como rodar | `README.md` |
| Arquitetura e limites de confiança | `ARCHITECTURE.md` |
| O que existe de verdade | `ROADMAP.md` |
| O que já foi feito | `docs/historico.md` |
| Por que foi feito assim | `docs/decisoes.md` |
| Como foi produzido | `docs/como-foi-feito.md` |
| Documentação externa | `docs/referencias.md` |
| Pedidos e correções grandes | `demandas/` |
