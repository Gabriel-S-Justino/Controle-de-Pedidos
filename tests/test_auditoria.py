from contextlib import closing
import json
import sqlite3
import unittest
from unittest.mock import patch
import test_fluxos
from database import get_connection


class AuditoriaTest(unittest.TestCase):
    def setUp(self):
        self.base = test_fluxos.FluxosTest()
        self.base.setUp()
        self.client = self.base.client

    def criar(self):
        resposta = self.client.post('/salvar', data=self.base.pedido(), headers={'X-Forwarded-For':'203.0.113.99'})
        self.assertEqual(resposta.status_code, 302)
        with closing(get_connection()) as conn, conn:
            return conn.execute('SELECT id FROM pedidos ORDER BY id DESC LIMIT 1').fetchone()['id']

    def test_historico_completo_e_dados_minimos(self):
        pedido_id = self.criar()
        dados = self.base.pedido(); dados.update(valor='250', email='privado@example.com', nova_observacao='conteudo privado')
        self.assertTrue(self.client.post(f'/editar/{pedido_id}', data=dados).json['success'])
        with patch('routes.pedidos.NOTIFICACOES_ATIVAS', False): self.client.post(f'/entregar/{pedido_id}')
        self.client.post(f'/apagar/{pedido_id}'); self.client.post(f'/restaurar/{pedido_id}')
        with closing(get_connection()) as conn, conn:
            eventos = conn.execute('SELECT * FROM eventos_auditoria WHERE pedido_id=? ORDER BY id', (pedido_id,)).fetchall()
        self.assertEqual([e['acao'] for e in eventos], ['pedido_criado','pedido_editado','entrega_marcada','pedido_excluido','pedido_restaurado'])
        self.assertTrue(all(e['ator'] == 'teste' for e in eventos))
        self.assertEqual(eventos[0]['origem'], '127.0.0.1')
        self.assertNotIn('privado@example.com', eventos[1]['detalhes'])
        self.assertNotIn('conteudo privado', eventos[1]['detalhes'])
        self.assertEqual(json.loads(eventos[1]['detalhes'])['alteracoes']['valor'], {'antes':100.0, 'depois':250.0})
        self.assertEqual(self.client.get(f'/pedido/{pedido_id}/historico').status_code, 200)
        pagina = self.client.get(f'/auditoria?pedido={pedido_id}').get_data(as_text=True)
        self.assertIn('Pedido editado', pagina)
        self.assertNotIn('privado@example.com', pagina)

    def test_autorizacao_e_bloqueio_de_edicao(self):
        pedido_id = self.criar()
        with closing(get_connection()) as conn, conn:
            with self.assertRaises(sqlite3.IntegrityError): conn.execute('DELETE FROM eventos_auditoria')
            with self.assertRaises(sqlite3.IntegrityError): conn.execute("UPDATE eventos_auditoria SET ator='outro'")
        with closing(test_fluxos.usuarios.get_connection()) as conn, conn:
            conn.execute("INSERT OR IGNORE INTO usuarios(username, senha_hash, perfil, ativo) VALUES ('nao_autorizado','irrelevante','operador',1)")
            conn.commit()
        with self.client.session_transaction() as sess: sess['usuario'] = 'nao_autorizado'
        self.assertEqual(self.client.get('/auditoria').status_code, 403)
        self.assertEqual(self.client.get(f'/pedido/{pedido_id}/historico').status_code, 403)
        with self.client.session_transaction() as sess: sess.clear()
        self.assertEqual(self.client.get('/auditoria').status_code, 302)

    def test_falha_no_registro_reverte_criacao(self):
        with patch('routes.pedidos.registrar', side_effect=RuntimeError('falha simulada')):
            with self.assertRaises(RuntimeError): self.client.post('/salvar', data=self.base.pedido())
        with closing(get_connection()) as conn, conn:
            self.assertEqual(conn.execute('SELECT count(*) FROM pedidos').fetchone()[0], 0)

    def test_eventos_autenticacao_e_notificacao(self):
        with patch('login.login.validar_login', return_value=(True, 'ok')):
            self.client.post('/login', data={'username':'teste', 'senha':'nao-registrar'})
        pedido_id = self.criar()
        with patch('services.notification_service.email_entregue', return_value=True):
            self.client.post(f'/entregar/{pedido_id}')
        self.client.post('/logout')
        with closing(get_connection()) as conn, conn:
            login = conn.execute("SELECT detalhes, ator FROM eventos_auditoria WHERE acao='login' ORDER BY id DESC LIMIT 1").fetchone()
            eventos = conn.execute("SELECT acao, resultado FROM eventos_auditoria WHERE pedido_id=? AND acao='notificacao_entrega'", (pedido_id,)).fetchall()
            saida = conn.execute("SELECT ator FROM eventos_auditoria WHERE acao='logout' ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(login['ator'], 'teste')
        self.assertNotIn('nao-registrar', login['detalhes'])
        self.assertEqual(eventos[0]['resultado'], 'sucesso')
        self.assertEqual(saida['ator'], 'teste')

    def test_falha_auditoria_reverte_edicao_e_entrega(self):
        pedido_id = self.criar()
        dados = self.base.pedido(); dados['valor'] = '250'
        with patch('routes.pedidos.registrar', side_effect=RuntimeError('falha simulada')):
            with self.assertRaises(RuntimeError): self.client.post(f'/editar/{pedido_id}', data=dados)
            with self.assertRaises(RuntimeError): self.client.post(f'/entregar/{pedido_id}')
        with closing(get_connection()) as conn, conn:
            pedido = conn.execute('SELECT valor, entregue FROM pedidos WHERE id=?', (pedido_id,)).fetchone()
        self.assertEqual((pedido['valor'], pedido['entregue']), (100, 0))

    def test_link_historico_exige_permissao(self):
        pedido_id = self.criar()
        self.assertIn(f'/auditoria?pedido={pedido_id}', self.client.get('/painel').get_data(as_text=True))
        with closing(test_fluxos.usuarios.get_connection()) as conn, conn:
            conn.execute("INSERT OR IGNORE INTO usuarios(username, senha_hash, perfil, ativo) VALUES ('nao_autorizado','irrelevante','operador',1)")
            conn.commit()
        with self.client.session_transaction() as sess: sess['usuario'] = 'nao_autorizado'
        self.assertNotIn(f'/auditoria?pedido={pedido_id}', self.client.get('/painel').get_data(as_text=True))

    def test_filtro_data_e_consulta_registrada(self):
        from datetime import datetime, timezone
        self.criar(); hoje = datetime.now(timezone.utc).date().isoformat()
        self.assertIn('Pedido criado', self.client.get('/auditoria?de='+hoje+'&ate='+hoje).get_data(as_text=True))
        with closing(get_connection()) as conn, conn:
            self.assertGreater(conn.execute("SELECT count(*) FROM eventos_auditoria WHERE acao='auditoria_consultada'").fetchone()[0], 0)

if __name__ == '__main__': unittest.main()
