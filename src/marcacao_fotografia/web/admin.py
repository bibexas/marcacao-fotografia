from flask import Blueprint, flash, redirect, render_template, request, url_for

from marcacao_fotografia.domain.estado_pedido import (
    ESTADOS_CANCELAVEIS_PELA_EQUIPA,
    EstadoPedido,
)
from marcacao_fotografia.web.seguranca import validar_csrf
from marcacao_fotografia.web.auth import login_required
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


# Converter o filtro do URL (?estado=Pendente) num estado válido, ou None
def _ler_filtro(valor: str | None) -> EstadoPedido | None:
    try:
        return EstadoPedido(valor) if valor else None
    except ValueError:
        return None


@admin_bp.route("/")
@login_required
def painel():
    servicos = obter_servicos()
    filtro = _ler_filtro(request.args.get("estado"))
    return render_template(
        "admin/dashboard.html",
        pedidos=servicos.pedido.listar_pedidos_com_detalhes(filtro),
        contagem=servicos.pedido.contar_pedidos_por_estado(),
        estados=[estado.value for estado in EstadoPedido],
        filtro=filtro.value if filtro else "",
        proximos=PROXIMO_ESTADO,
        rotulos=ROTULOS_ACAO,
        cancelaveis=CANCELAVEIS,
    )


@admin_bp.route("/pedidos/<int:id_pedido>/estado", methods=["POST"])
@login_required
def alterar_estado_pedido(id_pedido):
    validar_csrf()
    # Voltar ao mesmo filtro em que a equipa estava
    filtro = _ler_filtro(request.form.get("filtro"))
    destino = url_for("admin.painel", estado=filtro.value) if filtro else url_for("admin.painel")
    valor = request.form.get("estado", "")
    try:
        novo_estado = EstadoPedido(valor)
    except ValueError:
        flash("Estado de pedido inválido.", "erro")
        return redirect(destino)
    try:
        servicos = obter_servicos()
        servicos.pedido.alterar_estado_equipa(id_pedido, novo_estado)
        flash("Estado do pedido atualizado com sucesso.", "sucesso")
    except ValueError as erro:
        flash(str(erro), "erro")
    return redirect(destino)
