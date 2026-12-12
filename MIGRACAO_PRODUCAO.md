# Migração da aplicação de pedidos para a Nóvia

Este roteiro é para a instalação existente em Windows. Ele cria uma pasta nova com o código e **cópias** dos dados; não substitua os arquivos da instalação atual. Execute com uma pessoa responsável pelo sistema durante uma janela em que ninguém esteja usando a aplicação. Os nomes e caminhos abaixo são exemplos: confirme os seus antes de copiar.

## 1. Identifique os dados e pare a aplicação antiga

1. Anote a pasta onde o sistema atual está instalado, o endereço/porta e como o servidor é iniciado. Localize `databases/pedidos.db`, `databases/usuarios.db`, a pasta `uploads` e o arquivo `.env`. O caminho do banco de pedidos ou dos anexos pode ter sido alterado nas variáveis `DATABASE` e `UPLOAD_FOLDER` do `.env`.
2. Avise os usuários, encerre a aplicação antiga e confirme que não há outro processo ou tarefa agendada usando os bancos. **Aguarde todos os processos terminarem antes do backup.** Como o SQLite pode usar WAL, copiar apenas o arquivo `.db` com o servidor ligado pode produzir um backup incompleto.
3. Faça uma cópia integral da pasta antiga em um local seguro e separado. Guarde também uma segunda cópia intacta dos arquivos de banco, `.env` e `uploads`. Se existirem arquivos `-wal` ou `-shm`, mantenha-os junto aos respectivos bancos na cópia integral; não os descarte enquanto não tiver um backup consistente. Proteja esse backup: ele contém dados de usuários e credenciais.
4. Não ligue novamente a versão antiga enquanto a nova estiver em uso; duas versões escrevendo em bancos diferentes causariam perda de alterações na troca.

## 2. Baixe e prepare a nova pasta

1. No GitHub, abra a versão Nóvia indicada na entrega, selecione **Code → Download ZIP**, extraia em uma **pasta nova**, por exemplo `C:\Novia`. Não extraia por cima da instalação antiga.
2. Instale Python 3.10 ou superior e confirme no PowerShell com `py --version`. No PowerShell, entre na pasta extraída (aquela que contém `server.py`):

```powershell
cd C:\Novia
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements\requirements.txt
```

3. Copie o `.env` da instalação antiga para a raiz da nova pasta. Se não existir, copie `.env.example` para `.env` e configure os valores obrigatórios. Preserve a `SECRET_KEY` e as configurações SMTP existentes; não compartilhe nem publique o `.env`.
4. Abra o novo `.env` em um editor e confira `DATABASE` e `UPLOAD_FOLDER`. Para manter a cópia isolada, use os caminhos relativos abaixo (remova ou altere valores absolutos antigos):

```dotenv
DATABASE=databases/pedidos.db
UPLOAD_FOLDER=uploads
NOTIFICACOES_ATIVAS=false
PERMITIR_CADASTRO=false
```

Mantenha as variáveis SMTP e `SECRET_KEY` já existentes. `NOTIFICACOES_ATIVAS=false` desativa o scheduler e o envio ao marcar entrega. Configure `APP_BASE_URL` com o endereço real somente se desejar links nos e-mails. Ao utilizar o mesmo IP e porta da instalação antiga, não deixe as duas versões ligadas ao mesmo tempo.

## 3. Copie e confira os dados

1. Crie a pasta `databases` na instalação nova. Copie para ela **as cópias** dos bancos de pedidos e de usuários da instalação antiga, renomeando-os para `pedidos.db` e `usuarios.db` se necessário. O arquivo de usuários deve estar em `databases/usuarios.db`; as senhas existentes continuam válidas.
2. Copie a pasta de anexos antiga inteira para `uploads` na raiz nova, mantendo a estrutura de subpastas. Não copie apenas arquivos isolados.
3. Antes de iniciar a nova versão, execute:

```powershell
.\.venv\Scripts\python.exe scripts\verificar_dados.py
```

O comando é somente de leitura e mostra a integridade dos dois bancos, a quantidade de registros e quantos anexos referenciados estão ausentes. Anote os resultados. Se ele indicar erro ou anexos ausentes, **pare e corrija a cópia antes de continuar**. A quantidade inclui pedidos na lixeira; o painel exibe apenas pedidos não excluídos.

## 4. Inicialize e valide a cópia

1. Ainda na pasta nova, execute:

```powershell
.\.venv\Scripts\python.exe server.py
```

A inicialização cria colunas ausentes no banco copiado, inclusive `data_entrega`, sem apagar os registros. O banco de usuários também recebe eventuais colunas necessárias. Não interrompa o processo durante essa etapa. Use o endereço mostrado no terminal e entre com um usuário existente.
2. Confirme pedidos ativos, entregues e na lixeira; fornecedores, valores, datas, observações e pesquisa por referência. Abra anexos antigos e verifique se o dashboard e o painel mostram os dados esperados. Teste edição e restauração com um registro de teste, se disponível.
3. Após encerrar a aplicação nova, execute novamente `scripts\verificar_dados.py` e compare com os números anotados. Mudanças de contagem devem corresponder apenas aos testes realizados. Preserve o backup original intocado.
4. Se algo estiver incorreto, não prossiga: desligue a versão nova, mantenha os arquivos para análise e restaure a instalação antiga a partir do backup. Caso a nova versão tenha recebido alterações reais, não volte para o banco antigo sem reconciliá-las.

## 5. Ative notificações e libere aos usuários

1. Quando a cópia estiver validada, configure e teste o SMTP com destinatários autorizados. Com a aplicação parada, altere `NOTIFICACOES_ATIVAS=true` no `.env` e inicie `server.py`. O scheduler poderá enviar avisos pendentes assim que iniciar; confirme destinatários e estado dos pedidos antes de ativá-lo.
2. A migração preserva as flags existentes de notificações. A data de entrega de registros antigos pode não estar registrada; nesses casos a aplicação informa que a data é desconhecida, sem inventá-la.
3. Depois da validação com a equipe, substitua o atalho de inicialização para apontar para a nova pasta. Mantenha o backup e monitore os logs.

**Contas adicionais:** o primeiro usuário pode ser criado quando o banco de usuários está vazio. Com usuários existentes, novos cadastros ficam fechados por padrão. Para cadastrar outros usuários, em rede confiável e de forma temporária, ajuste `PERMITIR_CADASTRO=true`, reinicie, faça os cadastros e volte a `false`, reiniciando novamente. Enquanto estiver ativo, qualquer pessoa com acesso à aplicação poderá se cadastrar.

**Limite de notificação:** se o processo cair depois de o servidor SMTP aceitar uma mensagem e antes de o banco confirmar o envio, ela pode ser repetida. Teste com uma conta SMTP apropriada antes do uso real.
