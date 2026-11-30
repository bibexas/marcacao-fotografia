from dataclasses import dataclass, replace
from datetime import date, time, datetime
from .estado_pedido import (
    ESTADOS_CANCELAVEIS_PELA_EQUIPA,
    ESTADOS_CANCELAVEIS_PELO_CLIENTE,
    EstadoPedido,
)

# Tamanhos máximos (localização definida no esquema; observações limitadas pela aplicação)
TAMANHO_CODIGO = 8
TAMANHO_MAX_LOCALIZACAO = 200
TAMANHO_MAX_OBSERVACOES = 1000


class DadosPedidoInvalidos(ValueError):
    pass


class TransicaoEstadoInvalidaError(ValueError):
    pass


class HorarioIndisponivelError(ValueError):
    pass


@dataclass(frozen=True)
class Pedido:
    id_pedido: int | None
    codigo_consulta: str
    data_sessao: date
    hora_inicio: time
    hora_fim: time
    localizacao: str
    estado: EstadoPedido
    observacoes: str | None
    id_cliente: int
    id_tipo: int
    duracao: int = 0

    def __post_init__(self):

        if self.hora_fim <= self.hora_inicio:
            raise DadosPedidoInvalidos("A hora de fim deve ser posterior à hora de início.")

        if len(self.codigo_consulta) != TAMANHO_CODIGO:
            raise DadosPedidoInvalidos(
                f"O código de consulta deve ter exatamente {TAMANHO_CODIGO} caracteres."
            )

        localizacao_limpa = self.localizacao.strip()
        if not localizacao_limpa:
            raise DadosPedidoInvalidos("A localização é obrigatória.")
        if len(localizacao_limpa) > TAMANHO_MAX_LOCALIZACAO:
            raise DadosPedidoInvalidos(
                f"A localização não pode ter mais de {TAMANHO_MAX_LOCALIZACAO} caracteres."
            )

        observacoes_limpas = (self.observacoes or "").strip() or None
        if observacoes_limpas and len(observacoes_limpas) > TAMANHO_MAX_OBSERVACOES:
            raise DadosPedidoInvalidos(
                f"As observações não podem ter mais de {TAMANHO_MAX_OBSERVACOES} caracteres."
            )

        dt_inicio = datetime.combine(self.data_sessao, self.hora_inicio)
        dt_fim = datetime.combine(self.data_sessao, self.hora_fim)
        minutos = int((dt_fim - dt_inicio).total_seconds() / 60)

        object.__setattr__(self, "duracao", minutos)
        object.__setattr__(self, "localizacao", localizacao_limpa)
        object.__setattr__(self, "observacoes", observacoes_limpas)

    # Regras de cancelamento (RF06, RF10.1, RF10.2)
    def pode_ser_cancelado_pelo_cliente(self) -> bool:
        return self.estado in ESTADOS_CANCELAVEIS_PELO_CLIENTE

    def pode_ser_cancelado_pela_equipa(self) -> bool:
        return self.estado in ESTADOS_CANCELAVEIS_PELA_EQUIPA

    # Devolver uma cópia cancelada pelo cliente
    def cancelar_pelo_cliente(self) -> "Pedido":
        if not self.pode_ser_cancelado_pelo_cliente():
            raise TransicaoEstadoInvalidaError(
                "Não é possível cancelar online porque o pedido já foi confirmado ou processado. "
                "Por favor, contacte a equipa diretamente."
            )
        return replace(self, estado=EstadoPedido.CANCELADA)

    # Devolver uma cópia no novo estado, se a transição for permitida à equipa (RF10, RF10.2)
    def transitar_para(self, novo_estado: EstadoPedido) -> "Pedido":
        if novo_estado == EstadoPedido.CANCELADA:
            if not self.pode_ser_cancelado_pela_equipa():
                raise TransicaoEstadoInvalidaError(
                    f"Não é possível cancelar um pedido no estado '{self.estado.value}'."
                )
        elif novo_estado != self.estado.seguinte():
            raise TransicaoEstadoInvalidaError(
                "O estado deve seguir a ordem sequencial. "
                f"Não pode passar de '{self.estado.value}' para '{novo_estado.value}'."
            )
        return replace(self, estado=novo_estado)
