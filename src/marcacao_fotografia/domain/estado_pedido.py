from enum import Enum


# Definição dos estados possíveis para um pedido
class EstadoPedido(str, Enum):
    PENDENTE = "Pendente"
    CONFIRMADA = "Confirmada"
    REALIZADA = "Realizada"
    EM_TRATAMENTO = "Em Tratamento"
    ENTREGUE = "Entregue"
    CANCELADA = "Cancelada"

    # Devolver o estado seguinte no fluxo normal (None se não houver)
    def seguinte(self) -> "EstadoPedido | None":
        if self not in FLUXO_ESTADOS:
            return None
        indice = FLUXO_ESTADOS.index(self)
        if indice + 1 >= len(FLUXO_ESTADOS):
            return None
        return FLUXO_ESTADOS[indice + 1]


# Ordem pela qual a equipa faz avançar um pedido (RF10)
FLUXO_ESTADOS = (
    EstadoPedido.PENDENTE,
    EstadoPedido.CONFIRMADA,
    EstadoPedido.REALIZADA,
    EstadoPedido.EM_TRATAMENTO,
    EstadoPedido.ENTREGUE,
)

# Estados em que a equipa ainda pode cancelar o pedido (RF10.2)
ESTADOS_CANCELAVEIS_PELA_EQUIPA = frozenset({EstadoPedido.PENDENTE, EstadoPedido.CONFIRMADA})

# Estados em que o cliente ainda pode cancelar o pedido (RF06, RF10.1)
ESTADOS_CANCELAVEIS_PELO_CLIENTE = frozenset({EstadoPedido.PENDENTE})
