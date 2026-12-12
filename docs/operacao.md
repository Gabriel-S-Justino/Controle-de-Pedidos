# Administração e operação

## Backup

Faça backup dos dois bancos SQLite (`databases/pedidos.db` e `databases/usuarios.db`), da pasta de anexos e do `.env` em local seguro. Os dois bancos contêm auditoria. Interrompa todos os processos antes de copiar arquivos, ou utilize um procedimento comprovadamente consistente para SQLite/WAL. Preserve arquivos `-wal`/`-shm` quando aplicável e teste a restauração em pasta isolada. Guarde os logs conforme a política de retenção da organização.

Com a aplicação parada, `.\.venv\Scripts\python.exe scripts\verificar_dados.py` (Windows) verifica integridade, contagem dos dois bancos e presença de anexos referenciados. O comando não substitui teste de restauração.

## Problemas comuns

- **Não consigo entrar:** confirme login, senha, se a conta está ativa e se o banco de usuários correto foi copiado; bloqueio temporário também pode impedir tentativas.
- **A opção Auditoria não aparece:** confira se o perfil da conta é gestor ou administrador. A mudança passa a valer na próxima requisição.
- **Ninguém consegue administrar usuários após a migração:** com o servidor parado e backup feito, siga o comando de promoção inicial no guia de migração. Ele só funciona se não existir administrador ativo.
- **Anexos não abrem:** confira a cópia integral da pasta e `UPLOAD_FOLDER`; execute o verificador.
- **E-mails não são enviados:** confirme `NOTIFICACOES_ATIVAS`, SMTP, conectividade e logs. A versão de demonstração usa envio desativado.
- **Tela falha após atualização:** não sobrescreva o backup; confira configuração, dependências e migração em uma cópia antes de voltar à operação.

Logs técnicos são armazenados em `logs/AAAA/MM/DD/server.log` quando se usa `server.py`. Eles não substituem a trilha de auditoria. Restrinja acesso a dados e logs e defina retenção conforme as políticas da organização.
