# Operação dos pedidos

O **Dashboard** apresenta pedidos em aberto, atrasados, próximos do prazo, valores e distribuição de status. O **Painel de pedidos** reúne pesquisa, filtros e operações. O filtro de referência procura texto contido no histórico de observações e pode ser combinado com os demais filtros; em SQLite a comparação sem diferenciar maiúsculas e minúsculas cobre caracteres ASCII.

Use **Novo pedido** para abrir o modal. Preencha os campos obrigatórios, datas no formato `dd-mm-aaaa` e valores válidos. O formulário aceita anexos PDF, PNG, JPG/JPEG e XLSX, dentro do limite configurado. A edição mantém o histórico de observações e permite anexar uma nova observação. Um novo arquivo substitui o anterior após a atualização; mantenha backups quando precisar conservar versões antigas.

A tabela permite visualizar, editar, marcar/desmarcar entrega e mover para a lixeira. A lixeira permite restaurar. Para gestores e administradores, **Histórico** abre os eventos de um pedido na auditoria. Há paginação no painel.

Os status são exclusivos, em ordem de regra: entregue, atrasado, próximo do prazo (hoje até três dias), em trânsito, novo e aguardando envio. Um pedido próximo do prazo ou atrasado pode já ter embarcado. O painel e a auditoria não devem ser interpretados como comprovantes externos de entrega.
