"""Eventos estruturados; operações de pedido compartilham a transação principal."""
import json
import uuid
from datetime import datetime, timezone
from flask import has_request_context, request, session, g

CAMPOS = ('numero_pedido', 'fornecedor', 'transportadora', 'tipo_frete',
          'data_pedido', 'previsao_chegada', 'data_embarque', 'valor',
          'valor_nota', 'valor_frete', 'responsavel', 'vendedor', 'nota_fiscal', 'cte')


def contexto():
    if not has_request_context():
        return {'ator': 'sistema', 'origem': None, 'requisicao': str(uuid.uuid4())}
    if not getattr(g, 'auditoria_requisicao', None):
        g.auditoria_requisicao = str(uuid.uuid4())
    return {'ator': session.get('usuario') or 'anonimo', 'origem': request.remote_addr,
            'requisicao': g.auditoria_requisicao}


def alteracoes(antes, depois):
    antes, depois = dict(antes or {}), dict(depois or {})
    saida = {campo: {'antes': antes.get(campo), 'depois': depois.get(campo)}
             for campo in CAMPOS if antes.get(campo) != depois.get(campo)}
    for campo in ('email', 'observacao', 'arquivo'):
        if antes.get(campo) != depois.get(campo):
            saida[campo] = {'alterado': True}
    return saida


def registrar(conn, acao, pedido_id=None, detalhes=None, resultado='sucesso', ator=None):
    ctx = contexto()
    conn.execute('''INSERT INTO eventos_auditoria
        (ocorrido_em, ator, acao, pedido_id, resultado, origem, requisicao_id, detalhes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
        (datetime.now(timezone.utc).isoformat(timespec='seconds'), ator or ctx['ator'],
         acao, pedido_id, resultado, ctx['origem'], ctx['requisicao'],
         json.dumps(detalhes or {}, ensure_ascii=False, separators=(',', ':'))))


def registrar_conta(conn, acao, detalhes=None, resultado='sucesso', ator=None):
    """Registra administração de contas na mesma transação do banco de usuários."""
    ctx = contexto()
    conn.execute('''INSERT INTO eventos_contas
        (ocorrido_em, ator, acao, resultado, origem, requisicao_id, detalhes)
        VALUES (?, ?, ?, ?, ?, ?, ?)''',
        (datetime.now(timezone.utc).isoformat(timespec='microseconds'), ator or ctx['ator'],
         acao, resultado, ctx['origem'], ctx['requisicao'],
         json.dumps(detalhes or {}, ensure_ascii=False, separators=(',', ':'))))
