from datetime import date, time
import unittest
from unittest.mock import MagicMock, Mock

from marcacao_fotografia.domain.cliente import Cliente, DadosClienteInvalidos
from marcacao_fotografia.domain.estado_pedido import EstadoPedido
from marcacao_fotografia.domain.pedido import (
    DadosPedidoInvalidos,
    HorarioIndisponivelError,
    Pedido,
    TransicaoEstadoInvalidaError,
)
from marcacao_fotografia.repositories.pedido_repository import PedidoRepository
from marcacao_fotografia.services.cliente_service import ClienteService
from marcacao_fotografia.services.pedido_service import PedidoService


def criar_pedido(estado=EstadoPedido.PENDENTE, **alteracoes):
    dados = dict(
        id_pedido=1,
        codigo_consulta="ABC12345",
        data_sessao=date(2030, 6, 15),
        hora_inicio=time(10),
        hora_fim=time(12),
        localizacao="Faro",
        estado=estado,
        observacoes=None,
        id_cliente=1,
        id_tipo=1,
    )
    dados.update(alteracoes)
    return Pedido(**dados)


class TestTransicoesEstado(unittest.TestCase):
    def test_estado_seguinte_segue_o_fluxo(self):
        self.assertEqual(EstadoPedido.PENDENTE.seguinte(), EstadoPedido.CONFIRMADA)
        self.assertEqual(EstadoPedido.EM_TRATAMENTO.seguinte(), EstadoPedido.ENTREGUE)
        self.assertIsNone(EstadoPedido.ENTREGUE.seguinte())
        self.assertIsNone(EstadoPedido.CANCELADA.seguinte())

    def test_transitar_para_estado_seguinte(self):
        pedido = criar_pedido()
        confirmado = pedido.transitar_para(EstadoPedido.CONFIRMADA)
        self.assertEqual(confirmado.estado, EstadoPedido.CONFIRMADA)
        self.assertEqual(pedido.estado, EstadoPedido.PENDENTE)

    def test_nao_permite_saltar_estados(self):
        with self.assertRaises(TransicaoEstadoInvalidaError):
            criar_pedido().transitar_para(EstadoPedido.REALIZADA)

    def test_nao_permite_recuar_estados(self):
        with self.assertRaises(TransicaoEstadoInvalidaError):
            criar_pedido(EstadoPedido.REALIZADA).transitar_para(EstadoPedido.CONFIRMADA)

    def test_pedido_cancelado_nao_avanca(self):
        with self.assertRaises(TransicaoEstadoInvalidaError):
            criar_pedido(EstadoPedido.CANCELADA).transitar_para(EstadoPedido.CONFIRMADA)

    def test_equipa_cancela_pendente_e_confirmada(self):
        for estado in (EstadoPedido.PENDENTE, EstadoPedido.CONFIRMADA):
            cancelado = criar_pedido(estado).transitar_para(EstadoPedido.CANCELADA)
            self.assertEqual(cancelado.estado, EstadoPedido.CANCELADA)

    def test_equipa_nao_cancela_apos_realizada(self):
        for estado in (EstadoPedido.REALIZADA, EstadoPedido.EM_TRATAMENTO, EstadoPedido.ENTREGUE):
            with self.assertRaises(TransicaoEstadoInvalidaError):
                criar_pedido(estado).transitar_para(EstadoPedido.CANCELADA)

    def test_cliente_so_cancela_pendente(self):
        self.assertEqual(criar_pedido().cancelar_pelo_cliente().estado, EstadoPedido.CANCELADA)
        with self.assertRaisesRegex(TransicaoEstadoInvalidaError, "contacte a equipa"):
            criar_pedido(EstadoPedido.CONFIRMADA).cancelar_pelo_cliente()


class TestLimitesDeTamanho(unittest.TestCase):
    def test_localizacao_demasiado_longa(self):
        with self.assertRaisesRegex(DadosPedidoInvalidos, "200 caracteres"):
            criar_pedido(localizacao="x" * 201)

    def test_observacoes_demasiado_longas(self):
        with self.assertRaisesRegex(DadosPedidoInvalidos, "1000 caracteres"):
            criar_pedido(observacoes="x" * 1001)

    def test_observacoes_vazias_ficam_none(self):
        self.assertIsNone(criar_pedido(observacoes="   ").observacoes)

    def test_nome_demasiado_longo(self):
        with self.assertRaisesRegex(DadosClienteInvalidos, "100 caracteres"):
            Cliente(None, "x" * 101, "ana@exemplo.pt", "912345678")

    def test_email_demasiado_longo(self):
        with self.assertRaisesRegex(DadosClienteInvalidos, "100 caracteres"):
            Cliente(None, "Ana", "a" * 95 + "@exemplo.pt", "912345678")

    def test_telefone_aceita_espacos_e_indicativo(self):
        cliente = Cliente(None, "Ana", "ana@exemplo.pt", "+351 912 345-678")
        self.assertEqual(cliente.telefone, "351912345678")

    def test_telefone_com_letras_rejeitado(self):
        with self.assertRaises(DadosClienteInvalidos):
            Cliente(None, "Ana", "ana@exemplo.pt", "91234abcd")


class TestServicos(unittest.TestCase):
    def setUp(self):
        self.pedido_repo = Mock(spec=PedidoRepository)
        self.pedido_repo.atualizar.side_effect = lambda pedido: pedido
        self.pedido_repo.existe_sobreposicao.return_value = False
        self.service = PedidoService(self.pedido_repo, Mock(), Mock())

    def test_equipa_confirma_pedido(self):
        self.pedido_repo.procurar_id.return_value = criar_pedido()
        pedido = self.service.alterar_estado_equipa(1, EstadoPedido.CONFIRMADA)
        self.assertEqual(pedido.estado, EstadoPedido.CONFIRMADA)

    def test_confirmacao_recusada_com_sobreposicao(self):
        self.pedido_repo.procurar_id.return_value = criar_pedido()
        self.pedido_repo.existe_sobreposicao.return_value = True
        with self.assertRaises(HorarioIndisponivelError):
            self.service.alterar_estado_equipa(1, EstadoPedido.CONFIRMADA)
        self.pedido_repo.atualizar.assert_not_called()

    def test_transicao_invalida_nao_grava(self):
        self.pedido_repo.procurar_id.return_value = criar_pedido()
        with self.assertRaises(TransicaoEstadoInvalidaError):
            self.service.alterar_estado_equipa(1, EstadoPedido.ENTREGUE)
        self.pedido_repo.atualizar.assert_not_called()

    def test_obter_ou_criar_reutiliza_cliente_existente(self):
        cliente_repo = Mock()
        existente = Cliente(7, "Ana", "ana@exemplo.pt", "912345678")
        cliente_repo.procurar_email.return_value = existente
        cliente = ClienteService(cliente_repo).obter_ou_criar_cliente("Outro", "ana@exemplo.pt", "1")
        self.assertIs(cliente, existente)
        cliente_repo.guardar_cliente.assert_not_called()

    def test_obter_ou_criar_cria_cliente_novo(self):
        cliente_repo = Mock()
        cliente_repo.procurar_email.return_value = None
        cliente_repo.guardar_cliente.side_effect = lambda c: c
        cliente = ClienteService(cliente_repo).obter_ou_criar_cliente("Ana", "ana@exemplo.pt", "912345678")
        self.assertEqual(cliente.nome, "Ana")
        cliente_repo.guardar_cliente.assert_called_once()


class TestRepositorioConfirmacao(unittest.TestCase):
    def setUp(self):
        self.conexao = MagicMock()
        self.cursor = self.conexao.cursor.return_value.__enter__.return_value
        self.repo = PedidoRepository(self.conexao)

    def test_atualizar_confirmado_com_sobreposicao_faz_rollback(self):
        self.cursor.fetchone.return_value = {"?column?": 1}
        with self.assertRaises(HorarioIndisponivelError):
            self.repo.atualizar(criar_pedido(EstadoPedido.CONFIRMADA))
        self.conexao.rollback.assert_called_once()
        self.conexao.commit.assert_not_called()

    def test_guardar_pendente_nao_bloqueia_nem_verifica(self):
        self.cursor.fetchone.return_value = {"id_pedido": 5}
        pedido = self.repo.guardar_pedido(criar_pedido(id_pedido=None))
        self.assertEqual(pedido.id_pedido, 5)
        self.assertEqual(self.cursor.execute.call_count, 1)


if __name__ == "__main__":
    unittest.main()
