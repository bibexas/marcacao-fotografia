from datetime import date, time
import secrets
from urllib.parse import quote

from marcacao_fotografia.domain.estado_pedido import EstadoPedido
from marcacao_fotografia.domain.pedido import (
    TAMANHO_CODIGO,
    HorarioIndisponivelError,
    Pedido,
    TransicaoEstadoInvalidaError,
)
from marcacao_fotografia.repositories.pedido_repository import PedidoRepository
from marcacao_fotografia.repositories.cliente_repository import ClienteRepository
from marcacao_fotografia.repositories.tipo_evento_repository import TipoEventoRepository

__all__ = [
    "HorarioIndisponivelError",
    "PedidoNaoEncontradoError",
    "PedidoService",
    "TransicaoEstadoInvalidaError",
]


class PedidoNaoEncontradoError(ValueError):
    pass


class PedidoService:
    ALFABETO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    TAMANHO_CODIGO = TAMANHO_CODIGO

    def __init__(
        self,
        pedido_repo: PedidoRepository,
        cliente_repo: ClienteRepository,
        tipo_evento_repo: TipoEventoRepository,
    ):
        self.pedido_repo = pedido_repo
        self.cliente_repo = cliente_repo
        self.tipo_evento_repo = tipo_evento_repo

    # Gerar um código único para o pedido
    def _gerar_codigo_unico(self) -> str:
        while True:
            codigo = "".join(
                secrets.choice(self.ALFABETO_CODIGO)
                for _ in range(self.TAMANHO_CODIGO)
            )
            if not self.pedido_repo.procurar_codigo(codigo):
                return codigo

    # Criar um novo pedido
    def criar_pedido(
        self,
        id_cliente: int,
        id_tipo: int,
        data_sessao: date,
        hora_inicio: time,
        hora_fim: time,
        localizacao: str,
        observacoes: str | None = None,
    ) -> Pedido:
        if data_sessao < date.today():
            raise ValueError("A data da sessão não pode ser anterior à data atual.")

        if not self.cliente_repo.procurar_id(id_cliente):
            raise ValueError(f"Cliente com ID {id_cliente} não existe.")

        if not self.tipo_evento_repo.procurar_por_id(id_tipo):
            raise ValueError(f"Tipo de evento com ID {id_tipo} não existe.")

        if self.pedido_repo.existe_sobreposicao(data_sessao, hora_inicio, hora_fim):
            raise HorarioIndisponivelError("O horário selecionado já se encontra ocupado.")

        codigo = self._gerar_codigo_unico()

        novo_pedido = Pedido(
            id_pedido=None,
            codigo_consulta=codigo,
            data_sessao=data_sessao,
            hora_inicio=hora_inicio,
            hora_fim=hora_fim,
            localizacao=localizacao,
            estado=EstadoPedido.PENDENTE,
            observacoes=observacoes,
            id_cliente=id_cliente,
            id_tipo=id_tipo,
        )

        return self.pedido_repo.guardar_pedido(novo_pedido)

    # Consultar um pedido pelo código
    def consultar_por_codigo(self, codigo_consulta: str) -> Pedido:
        codigo_limpo = codigo_consulta.strip().upper()
        if len(codigo_limpo) != self.TAMANHO_CODIGO:
            raise PedidoNaoEncontradoError(
                f"O código de consulta deve ter exatamente {self.TAMANHO_CODIGO} caracteres."
            )
        pedido = self.pedido_repo.procurar_codigo(codigo_limpo)
        if not pedido:
            raise PedidoNaoEncontradoError(f"Pedido com código '{codigo_consulta}' não encontrado.")
        return pedido

    # Listar os pedidos com os dados do cliente, para o painel da equipa
    def listar_pedidos_com_detalhes(self, estado: EstadoPedido | None = None) -> list[dict]:
        return self.pedido_repo.listar_com_detalhes(estado)

    # Número de pedidos em cada estado (inclui os estados sem pedidos, com 0)
    def contar_pedidos_por_estado(self) -> dict[str, int]:
        contagem = self.pedido_repo.contar_por_estado()
        return {estado.value: contagem.get(estado.value, 0) for estado in EstadoPedido}

    # Listar os horários indisponíveis para uma determinada data
    def listar_horarios_indisponiveis(self, data_sessao: date) -> list[tuple[time, time]]:
        pedidos_confirmados = self.pedido_repo.listar_confirmados_por_data(data_sessao)
        return [(p.hora_inicio, p.hora_fim) for p in pedidos_confirmados]

    # Cancelar um pedido enquanto cliente (a regra está no domínio)
    def cancelar_pelo_cliente(self, codigo_consulta: str) -> Pedido:
        pedido = self.consultar_por_codigo(codigo_consulta)
        return self.pedido_repo.atualizar(pedido.cancelar_pelo_cliente())

    # Alterar o estado de um pedido (para uso interno da equipa)
    def alterar_estado_equipa(self, id_pedido: int, novo_estado: EstadoPedido) -> Pedido:
        pedido = self.pedido_repo.procurar_id(id_pedido)
        if not pedido:
            raise PedidoNaoEncontradoError(f"Pedido com ID {id_pedido} não encontrado.")

        pedido_atualizado = pedido.transitar_para(novo_estado)

        if novo_estado == EstadoPedido.CONFIRMADA and self.pedido_repo.existe_sobreposicao(
            pedido.data_sessao, pedido.hora_inicio, pedido.hora_fim, ignorar_id=pedido.id_pedido
        ):
            raise HorarioIndisponivelError(
                "Não é possível confirmar: já existe outro pedido confirmado neste horário."
            )

        return self.pedido_repo.atualizar(pedido_atualizado)

    # Gerar um link para o WhatsApp com uma mensagem pré-preenchida
    def gerar_link_whatsapp(self, telefone_destino: str, pedido: Pedido) -> str:
        telefone_limpo = "".join(filter(str.isdigit, telefone_destino))
        if not telefone_limpo.startswith("351") and len(telefone_limpo) == 9:
            telefone_limpo = f"351{telefone_limpo}"

        mensagem = (
            f"Olá! Gostaria de falar sobre o pedido de fotografia com o código {pedido.codigo_consulta} "
            f"para o dia {pedido.data_sessao.strftime('%d/%m/%Y')} "
            f"({pedido.hora_inicio.strftime('%H:%M')} - {pedido.hora_fim.strftime('%H:%M')}) "
            f"em {pedido.localizacao}."
        )
        return f"https://wa.me/{telefone_limpo}?text={quote(mensagem)}"