import unittest
from unittest.mock import MagicMock, Mock

from marcacao_fotografia.domain.cliente import Cliente, EmailJaExisteError
from marcacao_fotografia.domain.estado_pedido import EstadoPedido
from marcacao_fotografia.repositories.cliente_repository import ClienteRepository
from marcacao_fotografia.repositories.pedido_repository import PedidoRepository
from marcacao_fotografia.services.cliente_service import ClienteService
from marcacao_fotografia.services.pedido_service import PedidoService


class TestEmailDuplicado(unittest.TestCase):
    def setUp(self):
        self.conexao = MagicMock()
        self.cursor = self.conexao.cursor.return_value.__enter__.return_value
        self.repo = ClienteRepository(self.conexao)

    def test_insercao_usa_on_conflict(self):
        self.cursor.fetchone.return_value = {"id_cliente": 1}
        self.repo.guardar_cliente(Cliente(None, "Ana", "ana@exemplo.pt", "912345678"))
        self.assertIn("ON CONFLICT (email) DO NOTHING", self.cursor.execute.call_args[0][0])

    def test_email_repetido_lanca_erro_sem_rollback(self):
        self.cursor.fetchone.return_value = None
        with self.assertRaises(EmailJaExisteError):
            self.repo.guardar_cliente(Cliente(None, "Ana", "ana@exemplo.pt", "912345678"))
        self.conexao.commit.assert_called_once()
        self.conexao.rollback.assert_not_called()

    def test_envios_simultaneos_reutilizam_o_cliente(self):
        # 1.ª procura: ainda não existe; a inserção perde a corrida; 2.ª procura: já existe
        existente = Cliente(7, "Ana", "ana@exemplo.pt", "912345678")
        repo = Mock()
        repo.procurar_email.side_effect = [None, None, existente]
        repo.guardar_cliente.side_effect = EmailJaExisteError("já existe")

        cliente = ClienteService(repo).obter_ou_criar_cliente("Ana", "ana@exemplo.pt", "912345678")

        self.assertIs(cliente, existente)


class TestFiltroDoPainel(unittest.TestCase):
    def setUp(self):
        self.conexao = MagicMock()
        self.cursor = self.conexao.cursor.return_value.__enter__.return_value
        self.repo = PedidoRepository(self.conexao)

    def test_listar_sem_filtro_nao_usa_where(self):
        self.cursor.fetchall.return_value = []
        self.repo.listar_com_detalhes()
        query, parametros = self.cursor.execute.call_args[0]
        self.assertNotIn("WHERE", query)
        self.assertEqual(parametros, ())

    def test_listar_com_filtro_usa_parametro(self):
        self.cursor.fetchall.return_value = []
        self.repo.listar_com_detalhes(EstadoPedido.CONFIRMADA)
        query, parametros = self.cursor.execute.call_args[0]
        self.assertIn("WHERE p.estado = %s", query)
        self.assertEqual(parametros, ("Confirmada",))

    def test_contar_por_estado(self):
        self.cursor.fetchall.return_value = [
            {"estado": "Pendente", "total": 3},
            {"estado": "Entregue", "total": 1},
        ]
        self.assertEqual(self.repo.contar_por_estado(), {"Pendente": 3, "Entregue": 1})

    def test_servico_inclui_estados_sem_pedidos(self):
        repo = Mock()
        repo.contar_por_estado.return_value = {"Pendente": 3}
        contagem = PedidoService(repo, Mock(), Mock()).contar_pedidos_por_estado()
        self.assertEqual(contagem["Pendente"], 3)
        self.assertEqual(contagem["Cancelada"], 0)
        self.assertEqual(list(contagem), [estado.value for estado in EstadoPedido])


if __name__ == "__main__":
    unittest.main()
