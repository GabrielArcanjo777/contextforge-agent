# Context Compiler

Recebe tarefa, objetivo e orçamento. Reserva espaço para a tarefa (se só ela já passa do orçamento, o texto é cortado) e inclui candidatos por: memória nomeada, relação explícita, mesmo escopo, temperatura e prioridade de tipo (`file`, `decision`, `bug`, `fact`, `checkpoint`). Itens que não cabem são registrados em `omitted_ids`, que serve para inspeção e não vai para o modelo. Só o checkpoint mais recente disputa espaço: se ele não couber, nenhum entra.

Na V2, trechos de código e símbolos substituirão descrições integrais de arquivos.

