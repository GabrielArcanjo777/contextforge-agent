# Como foi feito

## Declaração

Desenvolvido com **agentes de IA**, sob minha direção: eu defini o problema (agente que perde contexto entre sessões e gasta token reenviando tudo), as regras e o que fica fora; os agentes implementaram boa parte do código.

É um **projeto de estudo** sobre como agentes de IA funcionam por dentro: memória, contexto, roteamento e custo.

## O que está verificado

| Verificação | Como |
|---|---|
| 77 testes | `python -m unittest discover -s tests -v`, local e no CI |
| Nenhum segredo rastreado | `python scripts/check_secrets.py`, no CI |
| Demo de ponta a ponta | `python -m agent demo`: 825 → 452 tokens (45% menos) no cenário da demo |

## O que não está verificado

- Economia de tokens em projeto real (o número acima é do cenário da demo).
- GitHub, OAuth e provedores reais contra contas de verdade — os testes usam mock e não acessam rede.
- Demo web em iPhone, Safari ou Firefox: o teste foi no Chromium, com tela de 375 e de 1280 px.
- Nenhuma revisão de segurança externa.
