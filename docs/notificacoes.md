# Notificações e e-mail

Por padrão `NOTIFICACOES_ATIVAS=false`. Com `true`, o servidor inicia o scheduler e tenta enviar uma notificação ao marcar entrega. A previsão de chegada é verificada no intervalo `NOTIFICATION_INTERVAL`; há avisos para prazo até três dias, atraso e entrega. Flags no banco evitam reenvios habituais e são reiniciadas quando a previsão é alterada. Uma alteração de prazo pode, portanto, gerar novos avisos.

Configure SMTP e `APP_BASE_URL` no `.env`; essa URL deve ser acessível aos destinatários. As mensagens podem incluir o anexo do pedido. Confirme destinatários, dados e configuração com uma conta SMTP de testes antes de ativar em produção. O processo serializa verificações no SQLite, mas se o servidor SMTP aceitar uma mensagem e o processo falhar antes de confirmar a transação, o aviso pode ser reenviado. E-mails históricos de entregas sem data registrada informam a data como desconhecida.

Os eventos de tentativa e resultado ficam na auditoria e os erros técnicos nos logs. Não existe fila externa, painel de reenvio manual nem garantia de entrega exatamente uma vez.
