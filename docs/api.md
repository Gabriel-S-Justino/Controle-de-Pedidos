# Rotas e integração

As rotas são internas à aplicação Flask. Acesso aos pedidos requer uma sessão ativa; a gestão de usuários exige perfil `admin` e a auditoria exige `admin` ou `gestor`. Os perfis e o estado da conta são verificados no servidor em cada requisição. Requisições que alteram dados devem incluir o token CSRF; essas rotas não constituem uma API pública versionada.

| Rota | Método | Finalidade |
| --- | --- | --- |
| `/login`, `/logout` | GET/POST no login; POST no logout (com CSRF) | Entrar e sair da sessão. |
| `/dashboard`, `/painel` | GET | Visão gerencial e lista operacional. |
| `/salvar` | POST | Criar pedido. O formulário assíncrono usa `X-Requested-With: XMLHttpRequest` e recebe JSON. |
| `/pedido/<id>` | GET | Consultar dados de um pedido ativo. |
| `/editar/<id>` | POST | Alterar dados e acrescentar observação. |
| `/entregar/<id>` | POST | Alternar situação de entrega. |
| `/apagar/<id>`, `/restaurar/<id>` | POST | Mover para lixeira ou restaurar. |
| `/lixeira` | GET | Listar pedidos removidos. |
| `/uploads/<caminho>` | GET | Acessar um anexo com sessão autenticada. |
| `/auditoria` | GET | Consulta de auditoria para gestores e administradores. |
| `/pedido/<id>/historico` | GET | Eventos do pedido para gestores e administradores. |
| `/usuarios` | GET | Listar contas, exclusivo de administradores. |
| `/cadastro` | GET/POST | Cadastro administrativo, exclusivo de administradores. |
| `/usuarios/<id>/permissoes` | POST | Atualizar perfil e situação, exclusivo de administradores. |

O formulário de cadastro recebe `username`, `email` opcional, `senha`, `confirmar_senha` e `perfil` (`admin`, `gestor` ou `operador`). O formulário de permissões recebe `perfil` e `ativo` (`1` ou `0`). O sistema impede retirar ou desativar o último administrador ativo. A autenticação usa cookie de sessão; sessão ausente redireciona ao login e perfil insuficiente retorna 403.

Detalhes de implementação podem mudar junto com a aplicação. Antes de integrar sistemas externos, defina uma API estável com autenticação e autorização próprias, documentação de contrato, limites e testes.

Erros de navegação 404 e CSRF são exibidos em páginas próprias; requisições JSON recebem erro JSON com status HTTP correspondente. Anexos novos e substituídos passam por verificação de extensão, MIME e assinatura básica.
