# Usuários e permissões

| Capacidade | Administrador da plataforma | Gestor | Operador |
| --- | --- | --- | --- |
| Dashboard, pedidos, entrega, anexos e lixeira | Sim | Sim | Sim |
| Consultar auditoria e histórico | Sim | Sim | Não |
| Cadastrar usuários | Sim | Não | Não |
| Alterar perfis e ativar/desativar contas | Sim | Não | Não |

A aplicação não distingue permissões operacionais de pedidos entre os três perfis. Os controles são verificados no servidor em cada requisição; uma conta desativada perde acesso na próxima requisição. As permissões antigas baseadas em `AUDITORES` ou `PERMITIR_CADASTRO` não são usadas nesta versão.

Um administrador acessa **Usuários**, cadastra uma conta informando login, senha inicial e perfil, ou altera perfil e situação em uma conta existente. O sistema impede desativar ou retirar o perfil do último administrador ativo. Dados de conta e mudanças de perfil/estado geram eventos de auditoria; senhas e e-mails não são gravados nesses eventos. Não há exclusão de contas pela interface.

Na migração, usuários existentes recebem perfil **operador**, sem mudar seus logins ou hashes de senha. O primeiro administrador é designado em uma operação local explícita; o login escolhido para esta instalação é `GABRIELJ`. Em seguida ele pode atribuir outros gestores e administradores. Caso o login não exista ou esteja inativo, o comando falha; confira o banco antes de prosseguir. Consulte [migração](migracao.md).

A versão atual não oferece recuperação de senha nem redefinição pela interface. Planeje com a equipe responsável um procedimento seguro de recuperação antes de depender desse recurso.
