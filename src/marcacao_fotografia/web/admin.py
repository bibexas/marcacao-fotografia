from flask import Blueprint, flash, redirect, render_template, request, url_for

from marcacao_fotografia.domain.estado_pedido import (
    ESTADOS_CANCELAVEIS_PELA_EQUIPA,
    EstadoPedido,
)
from marcacao_fotografia.web.seguranca import validar_csrf
from marcacao_fotografia.web.decorators import login_required
from marcacao_fotografia.web.servicos import obter_servicos

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

# Derivado das regras do domínio, para o painel mostrar só as ações permitidas
PROXIMO_ESTADO = {
    estado.value: estado.seguinte().value
    for estado in EstadoPedido
    if estado.seguinte() is not None
}
CANCELAVEIS = {estado.value for estado in ESTADOS_CANCELAVEIS_PELA_EQUIPA}
ROTULOS_ACAO = {
    EstadoPedido.CONFIRMADA.value: "Confirmar",
    EstadoPedido.REALIZADA.value: "Marcar como realizada",
    EstadoPedido.EM_TRATAMENTO.value: "Passar a em tratamento",
    EstadoPedido.ENTREGUE.value: "Marcar como entregue",
}


@admin_bp.route("/")
@login_required
def painel():
    servicos = obter_servicos()
    pedidos = servicos.pedido.listar_pedidos_com_detalhes()
    return render_template(
        "admin/dashboard.html",
        pedidos=pedidos,
        proximos=PROXIMO_ESTADO,
        rotulos=ROTULOS_ACAO,
        cancelaveis=CANCELAVEIS,
    )


@admin_bp.route("/pedidos/<int:id_pedido>/estado", methods=["POST"])
@login_required
def alterar_estado_pedido(id_pedido):
    validar_csrf()
    valor = request.form.get("estado", "")
    try:
        novo_estado = EstadoPedido(valor)
    except ValueError:
        flash("Estado de pedido inválido.", "erro")
        return redirect(url_for("admin.painel"))
    try:
        servicos = obter_servicos()
        servicos.pedido.alterar_estado_equipa(id_pedido, novo_estado)
        flash("Estado do pedido atualizado com sucesso.", "sucesso")
    except ValueError as erro:
        flash(str(erro), "erro")
    return redirect(url_for("admin.painel"))
