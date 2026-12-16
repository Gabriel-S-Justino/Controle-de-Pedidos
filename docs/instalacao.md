# Instalação e configuração

## Requisitos

Python 3.10 ou superior, acesso ao pacote de dependências e ambiente de rede compatível. O exemplo abaixo usa PowerShell no Windows e parte da pasta extraída que contém `server.py`.

```powershell
py --version
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements\requirements.txt
Copy-Item .env.example .env
```

No Linux, use `python3 -m venv .venv`, `.venv/bin/python -m pip install -r requirements/requirements.txt` e `cp .env.example .env`.

Edite `.env` antes de iniciar. São obrigatórios `SECRET_KEY`, `SMTP_USER` e `SMTP_PASSWORD`; mantenha os segredos fora do Git. Gere a chave com `python -c "import secrets; print(secrets.token_hex(32))"`. O SMTP é configurado mesmo quando as notificações estão desligadas. Se estiver migrando, preserve as configurações existentes conforme o [guia de migração](migracao.md).

| Variável | Uso |
| --- | --- |
| `DATABASE` | Caminho do banco SQLite de pedidos; padrão `databases/pedidos.db`. |
| `USERS_DATABASE` | Caminho do banco de usuários; padrão `databases/usuarios.db`. |
| `RATELIMIT_STORAGE_URI` | Armazenamento dos contadores; padrão `memory://`. Use backend compartilhado quando necessário. |
| `UPLOAD_FOLDER`, `LOG_FOLDER` | Caminhos dos anexos e logs. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_USE_TLS` | Configuração SMTP. |
| `NOTIFICACOES_ATIVAS` | `false` por padrão; quando `true`, permite o scheduler e envio de entrega. |
| `NOTIFICATION_INTERVAL` | Intervalo entre ciclos em segundos. |
| `APP_BASE_URL` | Endereço acessível aos usuários para links dos e-mails. |
| `SERVER_HOST`, `SERVER_PORT` | Endereço e porta do servidor; porta padrão 8080. |
| `MAX_CONTENT_LENGTH` | Tamanho máximo da requisição em bytes. |
| `ATRAS_DE_PROXY` | Use `true` somente com proxy confiável e acesso direto bloqueado; ativa `ProxyFix` e cookie seguro. |

Por padrão, o banco de usuários fica em `databases/usuarios.db`. A porta SMTP 465 usa TLS implícito; as demais usam STARTTLS se `SMTP_USE_TLS=true`. Não coloque `.env`, bancos, anexos, logs ou backups no repositório.

## Primeira conta em instalação vazia

Não existe cadastro público. Com a aplicação parada, crie o primeiro administrador no computador do servidor:

```powershell
.\.venv\Scripts\python.exe scripts\definir_admin_inicial.py --usuario GABRIELJ --criar
```

O comando solicita e confirma a senha sem exibi-la. Ela deve ter ao menos 8 caracteres, incluindo letra e número. `--criar` funciona apenas se o banco não tiver usuários. Em banco existente **não use `--criar`**: siga a migração.

Inicie com `.\.venv\Scripts\python.exe server.py`; este comando inicializa e migra os bancos e sobe o servidor. Em Linux use `.venv/bin/python server.py`. `app.py` é um servidor de desenvolvimento e não executa o mesmo processo de inicialização recomendado. A aplicação não é destinada a ser exposta diretamente à internet.
