"""Verifica cópias de bancos e anexos sem modificar arquivos."""
import argparse
import sqlite3
from pathlib import Path


def abrir(caminho):
    if not caminho.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")
    return sqlite3.connect(caminho.resolve().as_uri() + "?mode=ro", uri=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pedidos', type=Path, default=Path('databases/pedidos.db'))
    parser.add_argument('--usuarios', type=Path, default=Path('databases/usuarios.db'))
    parser.add_argument('--uploads', type=Path, default=Path('uploads'))
    args = parser.parse_args()
    problemas = 0
    for caminho, tabela in ((args.pedidos, 'pedidos'), (args.usuarios, 'usuarios')):
        try:
            with abrir(caminho) as conn:
                integridade = conn.execute('PRAGMA integrity_check').fetchone()[0]
                total = conn.execute(f'SELECT count(*) FROM {tabela}').fetchone()[0]
                print(f'{tabela}: {total} registros; integridade: {integridade}')
                if integridade != 'ok': problemas += 1
                if tabela == 'pedidos':
                    colunas = {r[1] for r in conn.execute('PRAGMA table_info(pedidos)')}
                    if 'arquivo' not in colunas:
                        print('AVISO: coluna arquivo ausente; anexos não puderam ser conferidos.'); problemas += 1
                    else:
                        arquivos = [r[0] for r in conn.execute("SELECT arquivo FROM pedidos WHERE arquivo IS NOT NULL AND arquivo != ''")]
                        raiz = args.uploads.resolve()
                        ausentes = sum(1 for nome in arquivos if not (raiz / nome).resolve().is_relative_to(raiz) or not (raiz / nome).is_file())
                        print(f'Anexos referenciados: {len(arquivos)}; ausentes ou inválidos: {ausentes}')
                        if ausentes: problemas += 1
        except (OSError, sqlite3.Error) as exc:
            print(f'ERRO em {tabela}: {exc}'); problemas += 1
    return 1 if problemas else 0

if __name__ == '__main__':
    raise SystemExit(main())
