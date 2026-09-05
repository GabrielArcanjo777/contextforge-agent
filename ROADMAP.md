# Roadmap

## V1 — implementada

- entidades endereçáveis, SQLite e event log;
- checkpoints, handoff e deltas por evento;
- Context Compiler com orçamento;
- roteador, modelo mock, ferramentas locais e cache;
- métricas, demo e testes.
- adapter OpenAI compatível e configuração por ambiente;
- análise AST nativa para Python, verificador e reconstrução do banco;
- CLI para inicialização, estado, análise, verificação e rebuild.

## V2 — implementada

- **Indexação multilíngue:** Python, Java, C#, JavaScript e TypeScript, com Tree-sitter opcional e indexador nativo de fallback.
- **Integração GitHub:** adapter configurável para issues, pull requests, branches, commits e comentários; tokens somente por ambiente e operações de escrita exigindo política explícita.
- **Integrações REST genéricas:** catálogo de ferramentas com autenticação configurável, timeout, retry limitado, validação de schema e auditoria de chamadas.
- **Política avançada de custo:** comparar fornecedores e modelos por capacidade, preço, latência e orçamento restante antes de cada chamada.
- **Compactação hierárquica:** resumos por tarefa, módulo, versão e projeto, preservando referências para eventos originais.
- **Retenção de memória:** promover e rebaixar informações entre memória quente, morna e fria com regras auditáveis.
- **CLI operacional completa:** criar, editar, relacionar e concluir tarefas, decisões, fatos, bugs, arquivos e checkpoints sem escrever Python.
- **OAuth para integrações:** fluxo seguro de autorização, armazenamento protegido de tokens, renovação e revogação; nunca registrar segredos no event log.
- **Validação da V2:** contratos externos são testáveis sem credenciais; ativação real usa variáveis de ambiente e política explícita de escrita.

## V3 — implementada

- **Orquestração multiagente:** planner, executor, verifier e memory writer independentes, com contratos de entrada e saída e isolamento de contexto.
- **Execução concorrente:** fila SQLite persistente, retomada após falha, idempotência, cancelamento, retry e workers locais concorrentes; o contrato permite trocar o executor por workers remotos.
- **Embeddings opcionais:** habilitar somente quando busca lexical, relações e símbolos forem insuficientes; medir precisão, custo e latência antes de ativar por padrão.
- **Interface gráfica:** painel local para tarefas, memória, decisões, bugs, checkpoints, custos, economia de tokens, ferramentas e handoffs.
- **Conectores adicionais:** cliente REST genérico e contratos isolados para serviços externos; conectores específicos podem ser adicionados sem alterar o núcleo.
- **Governança:** permissões por ferramenta, confirmação para ações destrutivas, trilha de auditoria, mascaramento de segredos e limites por projeto.
- **Avaliação contínua:** conjunto de cenários para medir continuidade, seleção de contexto, regressões, custo e qualidade entre modelos.
- **Validação da V3:** a demo avançada percorre indexação, fila persistente, quatro papéis de agente, governança e avaliações.

## Próximas integrações dependentes de ambiente

- Homologar GitHub contra uma conta/repositório escolhido pelo usuário.
- Homologar OAuth contra um provedor e callback registrados pelo usuário.
- Substituir workers locais por transporte remoto quando houver infraestrutura definida.
- Comparar um provedor real de embeddings contra o baseline lexical antes de ativá-lo.
- Empacotar o painel para implantação somente quando houver ambiente e política de acesso definidos.

## Fora de escopo até haver necessidade comprovada

- Treinar um modelo próprio.
- Tornar banco vetorial obrigatório.
- Substituir o event log por memória gerada apenas por LLM.
- Executar ações destrutivas sem política e autorização explícitas.
