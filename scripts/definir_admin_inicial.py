"""Inicialização local do administrador, somente quando não existir administrador ativo."""
import argparse
from getpass import getpass
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from login.login_database import init_db, definir_admin_inicial, criar_admin_inicial

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--usuario', required=True, help='Login exato da conta existente ou a criar')
parser.add_argument('--criar', action='store_true', help='Criar conta em banco vazio; senha solicitada sem exibição')
args = parser.parse_args()
init_db()
if args.criar:
    senha = getpass('Senha inicial: ')
    if senha != getpass('Confirme a senha: '):
        print('As senhas não coincidem.')
        raise SystemExit(1)
    ok, mensagem = criar_admin_inicial(args.usuario, senha)
else:
    ok, mensagem = definir_admin_inicial(args.usuario)
print(mensagem)
raise SystemExit(0 if ok else 1)
