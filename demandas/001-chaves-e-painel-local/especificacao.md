# Especificação

## Problemas

1. `OpenAICompatibleProvider` usava `OPENAI_API_KEY` ou, se não houvesse, `OPENROUTER_API_KEY`, sem olhar o `base_url`. Com as duas no `.env` e o OpenRouter selecionado, a chave da OpenAI ia para `openrouter.ai`.
2. `TerminalSession.configure` mantinha a chave ao trocar o `base_url` para outro host.
3. `POST /api/config` e `POST /api/exec` no painel (`serve`) aceitavam qualquer `Content-Type` e qualquer origem.

## Objetivo

Nenhuma chave chega a um host que não seja o do seu provedor, e nenhuma página de fora consegue reconfigurar o painel.

## Critério de aceite

1. Teste: com as duas chaves no ambiente, OpenRouter recebe a do OpenRouter, OpenAI a da OpenAI, e `127.0.0.1:11434` nenhuma.
2. Teste: trocar o `base_url` sem passar chave zera a chave.
3. Teste: POST `text/plain` ou com `Origin` externo recebe 403 e não muda o `base_url`; POST JSON de origem local funciona.
4. Os 21 testes anteriores continuam verdes.

## Risco

Quem usava um proxy próprio contando com a `OPENAI_API_KEY` do ambiente agora precisa passar a chave com `key <api_key>`. É o comportamento correto: só o usuário sabe se aquele host merece a chave.
