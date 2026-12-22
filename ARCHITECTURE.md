# Arquitetura

O fluxo da V1 é: solicitação → roteador por regras → estado → compilador de contexto → modelo/ferramenta → evento, métrica e checkpoint.

O estado atual em SQLite é uma projeção eficiente. O arquivo JSONL é a trilha append-only que permite reconstruir a versão mais recente das entidades. A V1 é síncrona, local e deliberadamente pequena.

V2 adiciona indexação multilíngue, clientes REST/GitHub, OAuth PKCE, memória hierárquica e roteamento de custo. V3 adiciona pipeline de quatro papéis, fila persistente, workers concorrentes, busca semântica opt-in, governança, painel HTTP local e avaliações.

Integrações remotas são adapters: sua presença no código não concede acesso. Escritas externas ficam bloqueadas por padrão, e segredos são obtidos no ambiente sem entrar no banco ou event log.

## Limites de confiança

- Ferramentas restringem caminhos ao diretório do projeto.
- Git aceita somente comandos de leitura predefinidos.
- Nenhuma chave é armazenada no código.
- O `MockModel` prova o contrato sem realizar chamadas externas.
- O provedor real é opt-in; cada chave só vai para o host do seu provedor (`key_env_for`) e testes nunca usam rede.
- O painel HTTP recusa POST sem `application/json` ou com origem externa, e qualquer pedido com `Host` que não seja local.
- O verificador aceita somente executáveis predefinidos e captura código de saída.

## Decisões

- SQLite antes de serviços distribuídos.
- Relações, escopo e metadados antes de embeddings.
- Estimativa configurável por caracteres antes de tokenizador específico.
- Event log como fonte histórica; tabelas como projeção de leitura.
