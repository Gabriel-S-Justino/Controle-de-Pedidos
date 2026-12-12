
# services/notification_service.py
"""Regras de disparo das notificações automáticas dos pedidos."""

import logging
import os
import threading
import time
from datetime import datetime
from urllib.parse import quote

import config
from auditoria import registrar
from config import NOTIFICATION_INTERVAL
from database import conectar
from helpers import converter_data
from services.email_service import email_alerta, email_atrasado, email_entregue

logger = logging.getLogger(__name__)

DIAS_ALERTA = 3


def _link_pedido(pedido_id) -> str | None:
    base_url = getattr(config, "APP_BASE_URL", None)
    if not base_url or pedido_id is None:
        return None
    return f"{base_url.rstrip('/')}/painel?abrir={quote(str(pedido_id), safe='')}"


def _preparar_pedido(pedido: dict) -> dict:
    """
    Mantém os dados originais do banco e acrescenta apenas metadados
    necessários à infraestrutura de notificação.
    """
    pedido["_link_sistema"] = _link_pedido(pedido.get("id"))

    arquivo = pedido.get("arquivo")
    pedido["_anexo_nome"] = os.path.basename(arquivo) if arquivo else None

    return pedido


def _processar_pedido(conn, pedido: dict, hoje) -> None:
    email = pedido.get("email")
    if not email:
        return

    pedido = _preparar_pedido(pedido)

    entregue = int(pedido.get("entregue") or 0)

    if entregue == 1:
        if pedido.get("email_entregue_enviado"):
            return

        # Pedidos antigos podem não ter data histórica registrada.
        data_entrega = converter_data(pedido.get("data_entrega"))

        enviado = email_entregue(email, pedido, data_entrega)
        registrar(conn, "notificacao_entrega", pedido["id"], resultado="sucesso" if enviado else "falha", ator="sistema")
        if enviado:
            conn.execute(
                "UPDATE pedidos SET email_entregue_enviado = 1 WHERE id = ?",
                (pedido["id"],),
            )
        return

    previsao = converter_data(pedido.get("previsao_chegada"))
    if not previsao:
        return

    dias = (previsao - hoje).days

    if dias < 0:
        if pedido.get("email_atraso_enviado"):
            return

        enviado = email_atrasado(email, pedido, abs(dias))
        registrar(conn, "notificacao_atraso", pedido["id"], resultado="sucesso" if enviado else "falha", ator="sistema")
        if enviado:
            conn.execute(
                "UPDATE pedidos SET email_atraso_enviado = 1 WHERE id = ?",
                (pedido["id"],),
            )
        return

    if 0 <= dias <= DIAS_ALERTA:
        if pedido.get("email_alerta_enviado"):
            return

        enviado = email_alerta(email, pedido, dias)
        registrar(conn, "notificacao_prazo", pedido["id"], resultado="sucesso" if enviado else "falha", ator="sistema")
        if enviado:
            conn.execute(
                "UPDATE pedidos SET email_alerta_enviado = 1 WHERE id = ?",
                (pedido["id"],),
            )


def verificar_pedido(pedido_id) -> None:
    # A transação bloqueia outra instância antes da leitura e envio.
    with conectar() as conn:
        conn.execute("BEGIN IMMEDIATE")
        linha = conn.execute("SELECT * FROM pedidos WHERE id=? AND deletado=0", (pedido_id,)).fetchone()
        if linha:
            _processar_pedido(conn, dict(linha), datetime.now().date())
        conn.commit()


def verificar_pedidos() -> None:
    with conectar() as conn:
        ids = [row["id"] for row in conn.execute("SELECT id FROM pedidos WHERE deletado=0").fetchall()]
    for pedido_id in ids:
        try:
            verificar_pedido(pedido_id)
        except Exception:
            logger.exception("Erro ao processar pedido id=%s", pedido_id)


def scheduler() -> None:
    logger.info("Scheduler de notificações iniciado.")

    while True:
        try:
            verificar_pedidos()
        except Exception:
            logger.exception("Erro no ciclo do scheduler.")

        time.sleep(NOTIFICATION_INTERVAL)


def iniciar_scheduler() -> None:
    thread = threading.Thread(
        target=scheduler,
        daemon=True,
        name="notification-scheduler",
    )
    thread.start()
    logger.info("Thread do scheduler iniciada.")