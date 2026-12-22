# Context Compiler

Recebe tarefa, objetivo e orçamento. Reserva espaço para a tarefa e inclui candidatos por: memória nomeada, relação explícita, mesmo escopo, temperatura e prioridade de tipo (`file`, `decision`, `bug`, `fact`, `checkpoint`). Itens que não cabem são registrados em `omitted_ids`, que serve para inspeção e não vai para o modelo. Só o checkpoint mais recente disputa espaço: se ele não couber, nenhum entra.

Na V2, trechos de código e símbolos substituirão descrições integrais de arquivos.

