from contextlib import closing
import os
import tempfile
import unittest
from unittest.mock import patch
from werkzeug.security import generate_password_hash
import test_fluxos
import login.login_database as banco
from database import get_connection


class PermissoesTest(unittest.TestCase):
    def setUp(self):
        self.base = test_fluxos.FluxosTest(); self.base.setUp(); self.client = self.base.client
        with closing(banco.get_connection()) as conn, conn:
            for nome, perfil in [('operador_teste','operador'), ('gestor_teste','gestor'), ('admin_teste','admin')]:
                conn.execute('INSERT OR IGNORE INTO usuarios(username, senha_hash, perfil, ativo) VALUES (?, ?, ?, 1)', (nome, generate_password_hash('Senha123'), perfil))
                conn.execute('UPDATE usuarios SET perfil=?, ativo=1 WHERE username=?', (perfil,nome))
            conn.commit()

    def como(self, username):
        with self.client.session_transaction() as sess: sess['usuario'] = username

    def test_matriz_de_permissoes_e_tentativa_direta(self):
        for nome, auditoria, usuarios in [('operador_teste',403,403),('gestor_teste',200,403),('admin_teste',200,200)]:
            self.como(nome)
            painel = self.client.get('/painel')
            self.assertEqual(painel.status_code, 200)
            self.assertEqual('href="/auditoria"' in painel.get_data(as_text=True), auditoria == 200)
            self.assertEqual('href="/usuarios"' in painel.get_data(as_text=True), usuarios == 200)
            self.assertEqual(self.client.get('/auditoria').status_code, auditoria)
            self.assertEqual(self.client.get('/usuarios').status_code, usuarios)
            if usuarios == 403:
                self.assertEqual(self.client.get('/cadastro').status_code,403)
                self.assertEqual(self.client.post('/cadastro',data={'username':'ataque','senha':'Senha123','confirmar_senha':'Senha123','perfil':'admin'}).status_code,403)
        anonimo = test_fluxos.app.test_client()
        self.assertEqual(anonimo.post('/cadastro').status_code,302)

    def test_admin_cria_altera_desativa_e_audita_sem_senha(self):
        self.como('admin_teste')
        with closing(banco.get_connection()) as conn, conn:
            conn.execute("DELETE FROM usuarios WHERE username='novo_teste'"); conn.commit()
        resp=self.client.post('/cadastro',data={'username':'novo_teste','senha':'Segredo123','confirmar_senha':'Segredo123','perfil':'operador'})
        self.assertEqual(resp.status_code,302)
        with closing(banco.get_connection()) as conn, conn:
            u=conn.execute("SELECT id FROM usuarios WHERE username='novo_teste'").fetchone()
        self.assertIsNotNone(u)
        self.client.post(f"/usuarios/{u['id']}/permissoes",data={'perfil':'gestor','ativo':'1'})
        self.como('novo_teste')
        self.assertEqual(self.client.get('/auditoria').status_code,200)
        self.como('admin_teste')
        self.client.post(f"/usuarios/{u['id']}/permissoes",data={'perfil':'operador','ativo':'0'})
        self.como('novo_teste')
        self.assertEqual(self.client.get('/painel').status_code,302)
        self.assertFalse(banco.validar_login('novo_teste','Segredo123')[0])
        self.como('admin_teste')
        pagina=self.client.get('/auditoria?acao=usuario_criado').get_data(as_text=True)
        self.assertIn('novo_teste',pagina)
        self.assertNotIn('Segredo123',pagina)
        with closing(banco.get_connection()) as conn, conn:
            eventos=conn.execute("SELECT ator,acao,detalhes FROM eventos_contas WHERE detalhes LIKE '%novo_teste%' ORDER BY id").fetchall()
        self.assertEqual([e['acao'] for e in eventos[-3:]],['usuario_criado','permissoes_alteradas','permissoes_alteradas'])
        self.assertTrue(all(e['ator']=='admin_teste' for e in eventos[-3:]))
        self.assertTrue(all('Segredo123' not in e['detalhes'] for e in eventos))

    def test_revogacao_de_gestor_atinge_sessao_existente(self):
        with closing(banco.get_connection()) as conn, conn:
            uid=conn.execute("SELECT id FROM usuarios WHERE username='gestor_teste'").fetchone()['id']
        self.como('gestor_teste'); self.assertEqual(self.client.get('/auditoria').status_code,200)
        self.como('admin_teste'); self.client.post(f'/usuarios/{uid}/permissoes',data={'perfil':'operador','ativo':'1'})
        self.como('gestor_teste'); self.assertEqual(self.client.get('/auditoria').status_code,403)

    def test_auditoria_unifica_contas_e_pedidos_com_paginacao(self):
        from auditoria import registrar_conta
        import re
        from html import unescape
        self.como('admin_teste')
        with closing(banco.get_connection()) as conn, conn:
            for i in range(55): registrar_conta(conn,'usuario_criado',{'usuario':f'pagina_{i}', 'perfil':'operador'})
        primeira = self.client.get('/auditoria?acao=usuario_criado').get_data(as_text=True)
        self.assertIn('Eventos anteriores', primeira)
        link = unescape(re.search(r'href="([^"]+)">Eventos anteriores', primeira).group(1))
        segunda = self.client.get(link).get_data(as_text=True)
        self.assertIn('pagina_0', segunda)
        self.assertNotIn('pagina_54', segunda)

    def test_ultimo_admin_e_rollback_da_auditoria(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(banco,'DB_PATH',os.path.join(pasta,'usuarios.db')):
            banco.init_db(); self.assertTrue(banco.criar_admin_inicial('admin','Senha123')[0])
            with closing(banco.get_connection()) as conn, conn: uid=conn.execute('SELECT id FROM usuarios').fetchone()['id']
            self.assertFalse(banco.atualizar_conta(uid,'operador',1)[0])
            self.assertFalse(banco.atualizar_conta(uid,'admin',0)[0])
            with patch('login.login_database.registrar_conta',side_effect=RuntimeError('falha simulada')):
                with self.assertRaises(RuntimeError): banco.cadastrar_conta('teste_novo','Senha123',None,'gestor')
            self.assertIsNone(banco.buscar_usuario_por_username('teste_novo'))

    def test_eventos_de_conta_nao_podem_ser_alterados(self):
        import sqlite3
        from auditoria import registrar_conta
        with tempfile.TemporaryDirectory() as pasta, patch.object(banco,'DB_PATH',os.path.join(pasta,'usuarios.db')):
            banco.init_db()
            with closing(banco.get_connection()) as conn, conn:
                registrar_conta(conn, 'usuario_criado', {'usuario':'exemplo'})
                with self.assertRaises(sqlite3.IntegrityError): conn.execute('DELETE FROM eventos_contas')
                with self.assertRaises(sqlite3.IntegrityError): conn.execute("UPDATE eventos_contas SET ator='outro'")

    def test_migracao_nao_promove_e_apenas_admin_escolhido(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(banco,'DB_PATH',os.path.join(pasta,'usuarios.db')):
            banco.init_db(); self.assertTrue(banco.criar_usuario('GABRIELJ','Senha123')[0]); self.assertTrue(banco.criar_usuario('colega','Senha123')[0])
            self.assertEqual(banco.buscar_usuario_por_username('GABRIELJ')['perfil'],'operador')
            self.assertTrue(banco.definir_admin_inicial('GABRIELJ')[0])
            self.assertEqual(banco.buscar_usuario_por_username('GABRIELJ')['perfil'],'admin')
            self.assertEqual(banco.buscar_usuario_por_username('colega')['perfil'],'operador')
            self.assertFalse(banco.definir_admin_inicial('colega')[0])

if __name__=='__main__': unittest.main()
