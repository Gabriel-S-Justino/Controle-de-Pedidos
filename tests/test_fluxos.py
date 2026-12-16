"""Fluxos essenciais com banco temporário e sem envio de e-mail."""
from contextlib import closing
import os
import io
import tempfile
from concurrent.futures import ThreadPoolExecutor
import unittest
from datetime import date, timedelta
from unittest.mock import patch

_temp = tempfile.TemporaryDirectory()
os.environ.update(SECRET_KEY='teste-local', NOTIFICACOES_ATIVAS='true', SMTP_USER='teste@example.com', SMTP_PASSWORD='teste', DATABASE=os.path.join(_temp.name, 'pedidos.db'), USERS_DATABASE=os.path.join(_temp.name, 'usuarios.db'), RATELIMIT_STORAGE_URI='memory://', UPLOAD_FOLDER=os.path.join(_temp.name, 'uploads'), LOG_FOLDER=os.path.join(_temp.name, 'logs'))
import login.login_database as usuarios
usuarios.DB_PATH = os.path.join(_temp.name, 'usuarios.db')
from app import app
from database import criar_banco, get_connection
from helpers import obter_status_operacional

class FluxosTest(unittest.TestCase):
    def setUp(self):
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        criar_banco()
        usuarios.init_db()
        from werkzeug.security import generate_password_hash
        with closing(usuarios.get_connection()) as conn, conn:
            conn.execute("INSERT OR IGNORE INTO usuarios (username, senha_hash, perfil, ativo) VALUES ('teste', ?, 'admin', 1)", (generate_password_hash('Senha123'),))
            conn.execute("UPDATE usuarios SET perfil='admin', ativo=1 WHERE username='teste'")
            conn.commit()
        with closing(get_connection()) as conn, conn:
            conn.execute('DELETE FROM pedidos')
        self.client = app.test_client()
        with self.client.session_transaction() as sess:
            sess['usuario'] = 'teste'

    def test_pagina_404_personalizada_com_e_sem_sessao(self):
        for client in (self.client, app.test_client()):
            with self.subTest(client=client):
                response = client.get('/rota-inexistente-teste')
                self.assertEqual(response.status_code, 404)
                self.assertIn('Não encontramos essa página', response.get_data(as_text=True))
                self.assertIn('/painel', response.get_data(as_text=True))
                self.assertIn('/login', response.get_data(as_text=True))
                self.assertIn('/static/css/errors.css', response.get_data(as_text=True))

    def test_404_json_preserva_contrato(self):
        response = self.client.get('/rota-inexistente-teste', headers={'Accept': 'application/json'})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json, {'success': False, 'error': 'Recurso não encontrado.'})
        response = self.client.get('/pedido/2147483647/historico')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json['error'], 'Pedido não encontrado')

    def test_csrf_invalido_html_e_json(self):
        with patch.dict(app.config, {'WTF_CSRF_ENABLED': True}):
            response = app.test_client().post('/login', data={'username': 'teste', 'csrf_token': 'invalido'})
            self.assertEqual(response.status_code, 400)
            self.assertIn('Sua sessão de segurança precisa ser renovada', response.get_data(as_text=True))
            for path, headers in (
                ('/salvar', {'X-Requested-With': 'XMLHttpRequest'}),
                ('/editar/1', {}),
                ('/entregar/1', {}),
                ('/apagar/1', {}),
                ('/restaurar/1', {}),
            ):
                with self.subTest(path=path):
                    response = self.client.post(path, headers=headers)
                    self.assertEqual(response.status_code, 400)
                    self.assertFalse(response.json['success'])
                    self.assertIn('Atualize a página', response.json['error'])

    def test_cabecalhos_em_respostas_normais_e_erros(self):
        for path, status in (('/painel', 302), ('/rota-inexistente-teste', 404), ('/static/css/errors.css', 200)):
            with self.subTest(path=path):
                response = app.test_client().get(path)
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')
                self.assertEqual(response.headers['X-Frame-Options'], 'DENY')
                self.assertEqual(response.headers['Referrer-Policy'], 'strict-origin-when-cross-origin')
                self.assertEqual(response.headers['Permissions-Policy'], 'camera=(), microphone=(), geolocation=()')
                csp = response.headers['Content-Security-Policy']
                for directive in ("default-src 'self'", "object-src 'none'", "frame-ancestors 'none'",
                                  'https://fonts.googleapis.com', 'https://fonts.gstatic.com'):
                    self.assertIn(directive, csp)
                response.close()

    def test_bloqueio_ip_externo_preservado(self):
        response = app.test_client().get('/rota-inexistente-teste', environ_overrides={'REMOTE_ADDR': '8.8.8.8'})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.headers['X-Frame-Options'], 'DENY')

    def test_filtros_recuperados(self):
        for numero, resp, vendedor in [('A-101', 'Equipe Norte', 'Vendedor A'), ('B-202', 'Equipe Sul', 'Vendedor B')]:
            dados = self.pedido(numero)
            dados.update(responsavel=resp, vendedor=vendedor)
            self.assertEqual(self.client.post('/salvar', data=dados).status_code, 302)
        for query in ('responsavel=Equipe+Norte', 'vendedor=Vendedor+A'):
            html = self.client.get('/painel?' + query).get_data(as_text=True)
            self.assertIn('#A-101', html)
            self.assertNotIn('#B-202', html)
            self.assertIn('name="responsavel"', html)
            self.assertIn('name="vendedor"', html)

    def test_anexo_falso_rejeitado_em_cadastro_e_edicao(self):
        dados = self.pedido()
        dados['arquivo'] = (io.BytesIO(b'arquivo falso'), 'pedido.pdf')
        response = self.client.post('/salvar', data=dados, headers={'X-Requested-With': 'XMLHttpRequest'})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json['success'])
        with closing(get_connection()) as conn:
            self.assertEqual(conn.execute('SELECT count(*) FROM pedidos').fetchone()[0], 0)
        self.client.post('/salvar', data=self.pedido())
        with closing(get_connection()) as conn:
            pedido_id = conn.execute('SELECT id FROM pedidos').fetchone()['id']
        dados = self.pedido()
        dados['arquivo'] = (io.BytesIO(b'arquivo falso'), 'pedido.pdf')
        response = self.client.post(f'/editar/{pedido_id}', data=dados)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json['success'])
        with closing(get_connection()) as conn:
            self.assertIsNone(conn.execute('SELECT arquivo FROM pedidos WHERE id=?', (pedido_id,)).fetchone()[0])

    def test_logout_exige_post_e_csrf(self):
        with patch.dict(app.config, {'WTF_CSRF_ENABLED': True}):
            self.assertEqual(self.client.get('/logout').status_code, 405)
            self.assertEqual(self.client.post('/logout').status_code, 400)
            with self.client.session_transaction() as sess:
                self.assertEqual(sess['usuario'], 'teste')
            from flask_wtf.csrf import generate_csrf
            with app.test_request_context():
                token = generate_csrf()
                from flask import session
                token_sessao = session['csrf_token']
            with self.client.session_transaction() as sess:
                sess['csrf_token'] = token_sessao
            self.assertEqual(self.client.post('/logout', data={'csrf_token': token}).status_code, 302)
            with self.client.session_transaction() as sess:
                self.assertNotIn('usuario', sess)

    def test_envio_anexo_respeita_pasta_e_falha_sem_arquivo(self):
        from email.mime.multipart import MIMEMultipart
        from pathlib import Path
        from services import email_service
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta) / 'uploads'
            raiz.mkdir()
            (raiz / 'nota.pdf').write_bytes(b'%PDF-1.4 teste')
            fora = Path(pasta) / 'fora.pdf'
            fora.write_bytes(b'%PDF-1.4 teste')
            with patch.object(email_service, 'UPLOAD_FOLDER', str(raiz)), patch.object(email_service, 'criar_conexao') as smtp:
                self.assertTrue(email_service._anexar_arquivo(MIMEMultipart(), 'nota.pdf'))
                self.assertFalse(email_service._anexar_arquivo(MIMEMultipart(), '../fora.pdf'))
                self.assertFalse(email_service._anexar_arquivo(MIMEMultipart(), str(fora)))
                self.assertFalse(email_service.enviar_email('teste@example.com', 'Teste', '<p>Teste</p>', anexo_path='ausente.pdf'))
                smtp.assert_not_called()

    def test_validacao_email_e_sanitizacao_assunto(self):
        from services.email_service import _destinatario_seguro, _sem_quebra_de_linha
        self.assertTrue(_destinatario_seguro('teste@example.com'))
        self.assertFalse(_destinatario_seguro('teste@'))
        self.assertFalse(_destinatario_seguro('teste@example.com\r\nBcc: outro@example.com'))
        self.assertEqual(_sem_quebra_de_linha('linha\r\nseguinte'), 'linha  seguinte')

    def pedido(self, numero='123'):
        hoje = date.today().isoformat()
        return dict(numero_pedido=numero, fornecedor='Fornecedor teste', transportadora='Transportadora', tipo_frete='Rodoviário', data_pedido=hoje, previsao_chegada=hoje, responsavel='Pessoa', email='teste@example.com', valor='100')

    def test_cadastro_entrega_lixeira_restauracao(self):
        self.assertEqual(self.client.post('/salvar', data=self.pedido()).status_code, 302)
        with closing(get_connection()) as conn, conn:
            pedido_id = conn.execute('SELECT id FROM pedidos').fetchone()['id']
        self.assertIn(b'Fornecedor teste', self.client.get('/painel').data)
        with patch('services.notification_service.email_entregue', return_value=True):
            self.assertTrue(self.client.post(f'/entregar/{pedido_id}').json['entregue'])
        self.assertTrue(self.client.post(f'/apagar/{pedido_id}').json['success'])
        self.assertIn(b'Fornecedor teste', self.client.get('/lixeira').data)
        self.assertTrue(self.client.post(f'/restaurar/{pedido_id}').json['success'])
        self.assertIn(b'Fornecedor teste', self.client.get('/painel').data)

    def test_edicao_e_anexo(self):
        dados = self.pedido()
        dados['arquivo'] = (io.BytesIO(b'%PDF-1.4 teste'), 'pedido.pdf')
        self.assertEqual(self.client.post('/salvar', data=dados).status_code, 302)
        with closing(get_connection()) as conn, conn:
            pedido_id = conn.execute('SELECT id FROM pedidos').fetchone()['id']
        dados = self.pedido()
        dados['fornecedor'] = 'Fornecedor atualizado'
        self.assertTrue(self.client.post(f'/editar/{pedido_id}', data=dados).json['success'])
        pedido = self.client.get(f'/pedido/{pedido_id}').json['pedido']
        self.assertEqual(pedido['fornecedor'], 'Fornecedor atualizado')
        resposta = self.client.get('/uploads/' + pedido['arquivo'])
        self.assertEqual(resposta.status_code, 200)
        resposta.close()

    def test_filtro_e_paginacao(self):
        for i in range(26): self.client.post('/salvar', data=self.pedido(str(i)))
        primeira = self.client.get('/painel?fornecedor=Fornecedor').get_data(as_text=True)
        segunda = self.client.get('/painel?fornecedor=Fornecedor&pagina=2').get_data(as_text=True)
        self.assertIn('26 resultado(s)', primeira)
        self.assertIn('Página 1 de 2', primeira)
        self.assertIn('Página 2 de 2', segunda)
        self.assertIn('fornecedor=Fornecedor', primeira)
        self.assertIn('0 resultado(s)', self.client.get('/painel?fornecedor=inexistente').get_data(as_text=True))

    def test_dashboard_separado_do_painel(self):
        self.client.post('/salvar', data=self.pedido())
        resumo = self.client.get('/dashboard').get_data(as_text=True)
        painel = self.client.get('/painel').get_data(as_text=True)
        self.assertIn('Pedidos em aberto', resumo)
        self.assertIn('Próximos do prazo', resumo)
        self.assertNotIn('id="formNovo"', resumo)
        self.assertIn('id="formNovo"', painel)
        self.assertEqual(self.client.get('/dashboard?status=Atrasado').status_code, 302)

    def test_filtro_referencia_em_observacoes(self):
        primeiro = self.pedido('REF-1')
        primeiro['observacao'] = 'Itens: ABC-123 e X_70'
        self.client.post('/salvar', data=primeiro)
        segundo = self.pedido('REF-2')
        segundo['observacao'] = 'Item XYZ-777'
        self.client.post('/salvar', data=segundo)
        resultado = self.client.get('/painel?referencia=abc-12').get_data(as_text=True)
        self.assertIn('#REF-1', resultado)
        self.assertNotIn('#REF-2', resultado)
        self.assertIn('value="abc-12"', resultado)
        self.assertIn('#REF-1', self.client.get('/painel?referencia=X_70').get_data(as_text=True))
        self.assertIn('0 resultado(s)', self.client.get('/painel?referencia=X_7Z').get_data(as_text=True))
        self.assertIn('0 resultado(s)', self.client.get('/painel?referencia=%25').get_data(as_text=True))
        self.assertIn('0 resultado(s)', self.client.get('/painel?referencia=ABC-123&fornecedor=inexistente').get_data(as_text=True))

    def test_formato_de_datas_no_fluxo(self):
        dados = self.pedido()
        hoje = date.today()
        dados['data_pedido'] = hoje.strftime('%d-%m-%Y')
        dados['previsao_chegada'] = (hoje + timedelta(days=2)).strftime('%d-%m-%Y')
        self.client.post('/salvar', data=dados)
        with closing(get_connection()) as conn, conn:
            pedido = conn.execute('SELECT id, data_pedido, previsao_chegada FROM pedidos').fetchone()
        self.assertEqual(pedido['data_pedido'], hoje.isoformat())
        self.assertIn(dados['previsao_chegada'], self.client.get('/painel').get_data(as_text=True))
        self.assertIn(dados['previsao_chegada'], self.client.get('/dashboard').get_data(as_text=True))
        self.assertTrue(self.client.post(f"/editar/{pedido['id']}", data=dados).json['success'])
        dados['previsao_chegada'] = '31-02-2026'
        self.assertFalse(self.client.post(f"/editar/{pedido['id']}", data=dados).json['success'])

    def test_valores_invalidos_e_preservacao_formulario(self):
        dados = self.pedido()
        dados['valor'] = 'abc'
        r = self.client.post('/salvar', data=dados, headers={'X-Requested-With':'XMLHttpRequest'})
        self.assertEqual(r.status_code, 400)
        self.assertIn('Valor total', r.json['error'])
        with closing(get_connection()) as conn, conn: self.assertEqual(conn.execute('SELECT count(*) FROM pedidos').fetchone()[0], 0)
        dados['valor'] = '1.234'
        self.client.post('/salvar', data=dados)
        with closing(get_connection()) as conn, conn: self.assertEqual(conn.execute('SELECT valor FROM pedidos').fetchone()[0], 1234)

    def test_edicao_rejeita_dados_invalidos(self):
        self.client.post('/salvar', data=self.pedido())
        with closing(get_connection()) as conn, conn: pedido_id = conn.execute('SELECT id FROM pedidos').fetchone()['id']
        dados = self.pedido(); dados.update(email='invalido', tipo_frete='inválido', transportadora='')
        self.assertFalse(self.client.post(f'/editar/{pedido_id}', data=dados).json['success'])
        with closing(get_connection()) as conn, conn: self.assertNotEqual(conn.execute('SELECT email FROM pedidos').fetchone()['email'], 'invalido')

    def test_alertas_reiniciados_quando_prazo_muda(self):
        from services.notification_service import verificar_pedidos
        self.client.post('/salvar', data=self.pedido())
        with closing(get_connection()) as conn, conn: pedido_id = conn.execute('SELECT id FROM pedidos').fetchone()['id']
        with patch('services.notification_service.email_alerta', return_value=True) as envio:
            verificar_pedidos()
            dados = self.pedido(); dados['previsao_chegada'] = (date.today() + timedelta(days=20)).isoformat()
            self.client.post(f'/editar/{pedido_id}', data=dados)
            dados['previsao_chegada'] = date.today().isoformat()
            self.client.post(f'/editar/{pedido_id}', data=dados)
            verificar_pedidos()
            self.assertEqual(envio.call_count, 2)

    def test_data_real_entrega_persistida_e_notificacao_unica(self):
        from services.notification_service import verificar_pedidos
        self.client.post('/salvar', data=self.pedido())
        with closing(get_connection()) as conn, conn: pedido_id = conn.execute('SELECT id FROM pedidos').fetchone()['id']
        with patch('services.notification_service.email_entregue', return_value=True) as envio:
            self.client.post(f'/entregar/{pedido_id}')
            verificar_pedidos()
            self.assertEqual(envio.call_count, 1)
        with closing(get_connection()) as conn, conn: self.assertEqual(conn.execute('SELECT data_entrega FROM pedidos').fetchone()[0], date.today().isoformat())

    def test_status_api_usa_datas_antigas(self):
        self.client.post('/salvar', data=self.pedido())
        with closing(get_connection()) as conn, conn:
            conn.execute('UPDATE pedidos SET previsao_chegada=?', ((date.today()-timedelta(days=1)).strftime('%d/%m/%Y'),)); conn.commit()
            pedido_id = conn.execute('SELECT id FROM pedidos').fetchone()['id']
        self.assertEqual(self.client.get(f'/pedido/{pedido_id}').json['pedido']['status_key'], 'atrasado')

    def test_link_de_notificacao(self):
        import config
        from services.notification_service import _link_pedido
        with patch.object(config, 'APP_BASE_URL', 'http://localhost:8080'):
            self.assertEqual(_link_pedido(42), 'http://localhost:8080/painel?abrir=42')
        self.assertEqual(self.client.get('/painel?abrir=42').status_code, 200)

    def test_cadastro_adicional_fechado_por_padrao(self):
        import login.login_database as usuario_db
        with tempfile.TemporaryDirectory() as pasta, patch.object(usuario_db, 'DB_PATH', os.path.join(pasta, 'usuarios.db')):
            usuario_db.init_db()
            self.assertTrue(usuario_db.criar_usuario('primeiro', 'Senha123', 'um@example.com', apenas_primeiro=True)[0])
            self.assertFalse(usuario_db.criar_usuario('segundo', 'Senha123', 'dois@example.com', apenas_primeiro=True)[0])

    def test_prioridade_ordenada_por_previsao(self):
        for numero, dias in [('antigo', -10), ('recente', -1)]:
            dados = self.pedido(numero)
            dados['data_pedido'] = (date.today() - timedelta(days=20)).isoformat()
            dados['previsao_chegada'] = (date.today() + timedelta(days=dias)).isoformat()
            self.client.post('/salvar', data=dados)
        resumo = self.client.get('/dashboard').get_data(as_text=True)
        self.assertLess(resumo.index('#antigo'), resumo.index('#recente'))

    def test_notificacao_concorrente_nao_duplica(self):
        from services.notification_service import verificar_pedido
        self.client.post('/salvar', data=self.pedido())
        with closing(get_connection()) as conn, conn: pedido_id = conn.execute('SELECT id FROM pedidos').fetchone()['id']
        with patch('services.notification_service.email_alerta', return_value=True) as envio:
            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(verificar_pedido, [pedido_id, pedido_id]))
            self.assertEqual(envio.call_count, 1)

    def test_entrega_nao_envia_quando_notificacoes_desativadas(self):
        self.client.post('/salvar', data=self.pedido())
        with closing(get_connection()) as conn, conn: pedido_id = conn.execute('SELECT id FROM pedidos').fetchone()['id']
        with patch('routes.pedidos.NOTIFICACOES_ATIVAS', False), patch('services.notification_service.email_entregue') as envio:
            self.assertTrue(self.client.post(f'/entregar/{pedido_id}').json['success'])
            envio.assert_not_called()

    def test_status_datas_e_prioridade_entregue(self):
        hoje = date.today()
        status = lambda d, entregue=0: obter_status_operacional(d.isoformat(), entregue, None, hoje.isoformat())['key']
        self.assertEqual(status(hoje - timedelta(days=1)), 'atrasado')
        self.assertEqual(status(hoje), 'proximo')
        self.assertEqual(status(hoje - timedelta(days=1), 1), 'entregue')

if __name__ == '__main__': unittest.main()
