"""Carregar pedidos de demonstração na base de dados.

Utilização:
    python scripts/dados_demo.py            # acrescenta os pedidos que ainda não existam
    python scripts/dados_demo.py --limpar   # apaga TODOS os pedidos e clientes antes

Os administradores e os tipos de evento nunca são apagados.
Cada pedido tem um código fixo e fácil de lembrar para a demonstração.
"""

import argparse
from datetime import date, time, timedelta

from marcacao_fotografia.database import iniciar_bd, obter_conexao
from marcacao_fotografia.domain.cliente import Cliente
from marcacao_fotografia.domain.estado_pedido import EstadoPedido
from marcacao_fotografia.domain.pedido import Pedido
from marcacao_fotografia.repositories.cliente_repository import ClienteRepository
from marcacao_fotografia.repositories.pedido_repository import PedidoRepository
from marcacao_fotografia.repositories.tipo_evento_repository import TipoEventoRepository

HOJE = date.today()

# (código, nome, email, telefone, tipo de evento, dias a partir de hoje,
#  início, fim, local, estado, observações)
PEDIDOS = [
    ("AGUARDA2", "Ana Silva", "ana.silva@exemplo.pt", "912345678", "Casamento", 14,
     time(15), time(20), "Quinta da Malafaia, Braga", EstadoPedido.PENDENTE,
     "Cerca de 120 convidados. Cerimónia ao ar livre às 16h."),
    ("CONFIRM3", "Rui Costa", "rui.costa@exemplo.pt", "913456789", "Corporativo", 7,
     time(10), time(13), "Altice Forum Braga", EstadoPedido.CONFIRMADA,
     "Conferência anual: oradores e fotografia de grupo no fim."),
    ("SOBREPO4", "Marta Sousa", "marta.sousa@exemplo.pt", "914567890", "Aniversário", 7,
     time(11), time(12, 30), "Parque da Ponte, Braga", EstadoPedido.PENDENTE,
     "Sobrepõe-se ao pedido CONFIRM3: serve para mostrar que a confirmação é recusada."),
    ("REALIZA5", "Joana Pereira", "joana.pereira@exemplo.pt", "915678901", "Festival", -12,
     time(21), time(23, 30), "Theatro Circo, Braga", EstadoPedido.REALIZADA, None),
    ("EMTRATA6", "Tiago Mendes", "tiago.mendes@exemplo.pt", "916789012", "Aniversário", -25,
     time(16), time(19), "Bom Jesus do Monte, Braga", EstadoPedido.EM_TRATAMENTO,
     "Festa surpresa dos 30 anos."),
    ("ENTREGA7", "Inês Rocha", "ines.rocha@exemplo.pt", "917890123", "Casamento", -40,
     time(14), time(22), "Mosteiro de Tibães", EstadoPedido.ENTREGUE, None),
    ("CANCELA8", "Pedro Alves", "pedro.alves@exemplo.pt", "918901234", "Corporativo", 21,
     time(9), time(12), "Startup Braga", EstadoPedido.CANCELADA, None),
]


def limpar(conexao) -> None:
    # Apagar as tabelas pedido e cliente e voltar a criá-las a partir do schema.sql
    with conexao.cursor() as cursor:
        cursor.execute("DROP TABLE IF EXISTS pedido")
        cursor.execute("DROP TABLE IF EXISTS cliente")
    conexao.commit()
    iniciar_bd()


def carregar(conexao) -> list[tuple[str, str, str]]:
    clientes = ClienteRepository(conexao)
    tipos = TipoEventoRepository(conexao)
    pedidos = PedidoRepository(conexao)
    criados = []

    for (codigo, nome, email, telefone, tipo, dias, inicio, fim, local, estado, obs) in PEDIDOS:
        if pedidos.procurar_codigo(codigo):
            continue

        tipo_evento = tipos.procurar_por_nome(tipo)
        if tipo_evento is None:
            raise SystemExit(f"O tipo de evento '{tipo}' não existe na base de dados.")

        cliente = clientes.procurar_email(email) or clientes.guardar_cliente(
            Cliente(None, nome, email, telefone)
        )
        pedidos.guardar_pedido(Pedido(
            id_pedido=None,
            codigo_consulta=codigo,
            data_sessao=HOJE + timedelta(days=dias),
            hora_inicio=inicio,
            hora_fim=fim,
            localizacao=local,
            estado=estado,
            observacoes=obs,
            id_cliente=cliente.id_cliente,
            id_tipo=tipo_evento.id_tipo,
        ))
        criados.append((codigo, estado.value, nome))
    return criados


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limpar", action="store_true",
                        help="apagar todos os pedidos e clientes antes de carregar os dados")
    parser.add_argument("--sim", action="store_true",
                        help="não pedir confirmação ao usar --limpar")
    args = parser.parse_args()

    iniciar_bd()
    conexao = obter_conexao()
    try:
        if args.limpar:
            if not args.sim:
                resposta = input("Isto apaga TODOS os pedidos e clientes. Continuar? (s/N) ")
                if resposta.strip().lower() not in ("s", "sim"):
                    print("Cancelado. Nada foi alterado.")
                    return
            limpar(conexao)
            print("Pedidos e clientes apagados; tabelas recriadas a partir do schema.sql.")

        criados = carregar(conexao)
    finally:
        conexao.close()

    if not criados:
        print("Os pedidos de demonstração já existiam. Nada foi acrescentado.")
        return
    print(f"{len(criados)} pedidos de demonstração criados:")
    for codigo, estado, nome in criados:
        print(f"  {codigo}  {estado:<14} {nome}")


if __name__ == "__main__":
    main()
