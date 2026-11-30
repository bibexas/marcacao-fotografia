from datetime import date, time

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from marcacao_fotografia import config
from marcacao_fotografia.services.pedido_service import (
    PedidoNaoEncontradoError,
    TransicaoEstadoInvalidaError,
)
from marcacao_fotografia.web.seguranca import permitir_requisicao, validar_csrf
from marcacao_fotografia.web.servicos import obter_servicos

publico_bp = Blueprint("publico", __name__)

MENSAGEM_LIMITE = "Demasiadas tentativas. Tente novamente mais tarde."

CAMPOS_OBRIGATORIOS = {
    "nome": "Nome",
    "email": "Email",
    "telefone": "Telefone",
    "id_tipo": "Tipo de evento",
    "data_sessao": "Data",
    "hora_inicio": "Hora de início",
    "hora_fim": "Hora de fim",
    "localizacao": "Localização",
}


# Converter texto do formulário, com mensagens de erro em português
def _converter_inteiro(valor: str, campo: str) -> int:
    try:
        return int(valor)
    except ValueError:
        raise ValueError(f"O campo '{campo}' tem um valor inválido.") from None


def _converter_data(valor: str) -> date:
    try:
        return date.fromisoformat(valor)
    except ValueError:
        raise ValueError("A data indicada é inválida.") from None


def _converter_hora(valor: str, campo: str) -> time:
    try:
        return time.fromisoformat(valor)
    except ValueError:
        raise ValueError(f"A {campo.lower()} indicada é inválida.") from None


# Ler e validar os campos do formulário de marcação (RF12, RF12.1)
def _ler_formulario_pedido() -> dict:
    dados = {campo: request.form.get(campo, "").strip() for campo in CAMPOS_OBRIGATORIOS}
    em_falta = [rotulo for campo, rotulo in CAMPOS_OBRIGATORIOS.items() if not dados[campo]]
    if em_falta:
        raise ValueError("Campo(s) obrigatório(s) em falta: " + ", ".join(em_falta) + ".")

    return {
        "nome": dados["nome"],
        "email": dados["email"],
        "telefone": dados["telefone"],
        "id_tipo": _converter_inteiro(dados["id_tipo"], "Tipo de evento"),
        "data_sessao": _converter_data(dados["data_sessao"]),
        "hora_inicio": _converter_hora(dados["hora_inicio"], "Hora de início"),
        "hora_fim": _converter_hora(dados["hora_fim"], "Hora de fim"),
        "localizacao": dados["localizacao"],
        "observacoes": request.form.get("observacoes", "").strip() or None,
    }


@publico_bp.route("/", methods=["GET"])
def inicio():
    return render_template("inicio.html")


@publico_bp.route("/portfolio", methods=["GET"])
def portfolio():
    return render_template("portfolio.html")


@publico_bp.route("/servicos", methods=["GET"])
def servicos():
    return render_template("servicos.html")


@publico_bp.route("/sobre", methods=["GET"])
def sobre():
    return render_template("sobre.html")


@publico_bp.route("/contacto", methods=["GET"])
def contacto():
    return render_template(
        "contacto.html",
        tipos_evento=obter_servicos().tipo_evento.listar_tipos_evento(),
    )


# Horários ocupados por pedidos confirmados numa data (RF07)
@publico_bp.route("/horarios-indisponiveis", methods=["GET"])
def horarios_indisponiveis():
    if not permitir_requisicao("horarios", 30):
        return jsonify({"erro": "Demasiados pedidos."}), 429

    data_str = request.args.get("data", "")
    try:
        data_sessao = date.fromisoformat(data_str)
    except ValueError:
        return jsonify({"erro": "Data inválida."}), 400

    horarios = obter_servicos().pedido.listar_horarios_indisponiveis(data_sessao)
    return jsonify({
        "data": data_str,
        "horarios": [
            {"inicio": inicio.strftime("%H:%M"), "fim": fim.strftime("%H:%M")}
            for inicio, fim in horarios
        ],
    })


# Submeter um pedido de marcação (RF01, RF03, RF16)
@publico_bp.route("/submeter", methods=["POST"])
def submeter_pedido():
    if not permitir_requisicao("submeter", 5):
        return MENSAGEM_LIMITE, 429
    validar_csrf()
    try:
        dados = _ler_formulario_pedido()
        servicos = obter_servicos()
        cliente = servicos.cliente.obter_ou_criar_cliente(
            dados["nome"], dados["email"], dados["telefone"]
        )
        pedido = servicos.pedido.criar_pedido(
            id_cliente=cliente.id_cliente,
            id_tipo=dados["id_tipo"],
            data_sessao=dados["data_sessao"],
            hora_inicio=dados["hora_inicio"],
            hora_fim=dados["hora_fim"],
            localizacao=dados["localizacao"],
            observacoes=dados["observacoes"],
        )
    except ValueError as error:
        flash(f"Erro ao submeter pedido: {error}", "erro")
        return redirect(url_for("publico.contacto"))

    flash(
        f"Pedido submetido com sucesso! Código de consulta: {pedido.codigo_consulta}",
        "sucesso",
    )
    return render_template(
        "contacto.html",
        tipos_evento=servicos.tipo_evento.listar_tipos_evento(),
        pedido_criado=pedido,
        link_whatsapp=servicos.pedido.gerar_link_whatsapp(config.WHATSAPP_PHONE, pedido),
    )


# Consultar o estado de um pedido pelo código (RF04)
@publico_bp.route("/consultar", methods=["GET", "POST"])
def consultar_pedido():
    if request.method == "GET":
        return render_template(
            "consultar.html",
            codigo_consulta=request.args.get("codigo", ""),
        )

    if not permitir_requisicao("consultar", 10):
        return MENSAGEM_LIMITE, 429
    validar_csrf()
    codigo = request.form.get("codigo_consulta", "").strip()
    if not codigo:
        flash("Indique o código de consulta.", "erro")
        return redirect(url_for("publico.consultar_pedido"))

    servicos = obter_servicos()
    try:
        pedido = servicos.pedido.consultar_por_codigo(codigo)
    except PedidoNaoEncontradoError as error:
        flash(str(error), "erro")
        return redirect(url_for("publico.consultar_pedido", codigo=codigo))

    return render_template(
        "consultar.html",
        codigo_consulta=codigo,
        pedido_consultado=pedido,
        link_whatsapp=servicos.pedido.gerar_link_whatsapp(config.WHATSAPP_PHONE, pedido),
    )


# Cancelar um pedido pendente pelo código (RF06, RF06.1)
@publico_bp.route("/cancelar/<codigo>", methods=["POST"])
def cancelar_pedido(codigo):
    if not permitir_requisicao("cancelar", 5):
        return MENSAGEM_LIMITE, 429
    validar_csrf()
    try:
        obter_servicos().pedido.cancelar_pelo_cliente(codigo)
        flash(f"O pedido {codigo} foi cancelado com sucesso.", "sucesso")
    except (PedidoNaoEncontradoError, TransicaoEstadoInvalidaError) as error:
        flash(str(error), "erro")
    return redirect(url_for("publico.consultar_pedido", codigo=codigo))
