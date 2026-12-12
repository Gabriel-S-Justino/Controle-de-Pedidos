"""Valida migração em cópias sintéticas sem acessar dados reais."""
from contextlib import closing
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import database
import login.login_database as usuarios


class MigracaoTest(unittest.TestCase):
    def test_migracao_repetida_preserva_dados_e_usuarios(self):
        with tempfile.TemporaryDirectory() as pasta:
            pedidos = os.path.join(pasta, 'pedidos.db')
            usuarios_db = os.path.join(pasta, 'usuarios.db')
            with sqlite3.connect(pedidos) as conn:
                conn.execute('CREATE TABLE pedidos (id INTEGER PRIMARY KEY, fornecedor TEXT, transportadora TEXT, tipo_frete TEXT, data_pedido TEXT, previsao_chegada TEXT, valor REAL, responsavel TEXT, arquivo TEXT, entregue INTEGER DEFAULT 0, deletado INTEGER DEFAULT 0)')
                conn.execute("INSERT INTO pedidos VALUES (1, 'Fornecedor legado', 'Transporte', 'Rodoviário', '2025-01-01', '2025-02-01', 1234.5, 'Equipe', '2025/01/nota.pdf', 0, 0)")
                conn.commit()
            with patch.object(usuarios, 'DB_PATH', usuarios_db), patch.object(database, 'DATABASE', pedidos):
                usuarios.init_db()
                self.assertTrue(usuarios.criar_usuario('legado', 'Senha123', 'legado@example.com')[0])
                database.criar_banco()
                database.criar_banco()
                usuarios.init_db()
                self.assertTrue(usuarios.validar_login('legado', 'Senha123')[0])
                with closing(database.get_connection()) as conn, conn:
                    pedido = conn.execute('SELECT * FROM pedidos WHERE id=1').fetchone()
                    self.assertEqual(pedido['fornecedor'], 'Fornecedor legado')
                    self.assertEqual(pedido['valor'], 1234.5)
                    self.assertEqual(pedido['arquivo'], '2025/01/nota.pdf')
                    self.assertIsNone(pedido['data_entrega'])
                    self.assertEqual(conn.execute('SELECT count(*) FROM eventos_auditoria').fetchone()[0], 0)
                    self.assertEqual(conn.execute('SELECT count(*) FROM pedidos').fetchone()[0], 1)

if __name__ == '__main__':
    unittest.main()
