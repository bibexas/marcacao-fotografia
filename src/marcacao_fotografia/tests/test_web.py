from datetime import date, time
import unittest
from unittest.mock import Mock, patch

from marcacao_fotografia import config

# A aplicação exige uma chave secreta; nos testes usa-se uma fixa se não existir .env
config.FLASK_SECRET_KEY = config.FLASK_SECRET_KEY or "chave-de-teste"

from marcacao_fotografia.app import criar_app  # noqa: E402
from marcacao_fotografia.domain.administrador import Administrador  # noqa: E402
from marcacao_fotografia.domain.cliente import Cliente  # noqa: E402
from marcacao_fotografia.domain.estado_pedido import EstadoPedido  # noqa: E402
from marcacao_fotografia.domain.pedido import (  # noqa: E402
    HorarioIndisponivelError,
    Pedido,
    TransicaoEstadoInvalidaError,
)
from marcacao_fotografia.domain.tipo_evento import TipoEvento  # noqa: E402
from marcacao_fotografia.services.auth_service import (  # noqa: E402
    AdministradorNaoEncontradoError,
    CredenciaisInvalidasError,
)
from marcacao_fotografia.services.pedido_service import PedidoNaoEncontradoError  # noqa: E402

TOKEN = "token-csrf-de-teste"
MODULOS_COM_SERVICOS = ("publico", "auth", "admin")
MODULOS_COM_LIMITE = ("publico", "auth")


def criar_pedido(estado=EstadoPedido.PENDENTE):
    return Pedido(
        id_pedido=1,
        codigo_consulta="ABCD2345",
        data_sessao=date(2030, 6, 15),
        hora_inicio=time(10),
        hora_fim=time(12),
        localizacao="Faro",
        estado=estado,
        observacoes=None,
        id_cliente=1,
        id_tipo=1,
    )


class BaseWebTest(unittest.TestCase):
    def setUp(self):
        self.app = criar_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

        self.servicos = Mock()
        self.servicos.tipo_evento.listar_tipos_evento.return_value = [TipoEvento(1, "Casamento")]
        self.servicos.pedido.gerar_link_whatsapp.return_value = "https://wa.me/351900000000"

        for modulo in MODULOS_COM_SERVICOS:
            self._patch(f"marcacao_fotografia.web.{modulo}.obter_servicos", return_value=self.servicos)
        self.limite = {}
        for modulo in MODULOS_COM_LIMITE:
            self.limite[modulo] = self._patch(
                f"marcacao_fotografia.web.{modulo}.permitir_requisicao", return_value=True
            )

        with self.client.session_transaction() as sessao:
            sessao["_csrf_token"] = TOKEN

    def _patch(self, alvo, **kwargs):
        patcher = patch(alvo, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def post(self, url, dados=None, **kwargs):
        dados = {"_csrf_token": TOKEN, **(dados or {})}
        return self.client.post(url, data=dados, **kwargs)

    def texto(self, resposta):
        return resposta.get_data(as_text=True)


class TestPaginasPublicas(BaseWebTest):
    def test_paginas_estaticas_respondem(self):
        for url in ("/", "/portfolio", "/servicos", "/sobre", "/consultar", "/login"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_contacto_lista_tipos_de_evento(self):
        resposta = self.client.get("/contacto")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("Casamento", self.texto(resposta))

    def test_pagina_inexistente_devolve_404(self):
        self.assertEqual(self.client.get("/nao-existe").status_code, 404)


class TestHorariosIndisponiveis(BaseWebTest):
    def test_devolve_horarios_confirmados(self):
        self.servicos.pedido.listar_horarios_indisponiveis.return_value = [(time(10), time(12))]
        resposta = self.client.get("/horarios-indisponiveis?data=2030-06-15")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.get_json()["horarios"], [{"inicio": "10:00", "fim": "12:00"}])

    def test_data_invalida_devolve_400(self):
        resposta = self.client.get("/horarios-indisponiveis?data=ontem")
        self.assertEqual(resposta.status_code, 400)

    def test_limite_de_pedidos_devolve_429(self):
        self.limite["publico"].return_value = False
        resposta = self.client.get("/horarios-indisponiveis?data=2030-06-15")
        self.assertEqual(resposta.status_code, 429)


class TestSubmeterPedido(BaseWebTest):
    DADOS_VALIDOS = {
        "nome": "Ana",
        "email": "ana@exemplo.pt",
        "telefone": "912345678",
        "id_tipo": "1",
        "data_sessao": "2030-06-15",
        "hora_inicio": "10:00",
        "hora_fim": "12:00",
        "localizacao": "Faro",
    }

    def setUp(self):
        super().setUp()
        self.servicos.cliente.obter_ou_criar_cliente.return_value = Cliente(
            1, "Ana", "ana@exemplo.pt", "912345678"
        )
        self.servicos.pedido.criar_pedido.return_value = criar_pedido()

    def test_submeter_com_sucesso_mostra_codigo(self):
        resposta = self.post("/submeter", self.DADOS_VALIDOS)
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("ABCD2345", self.texto(resposta))
        self.servicos.pedido.criar_pedido.assert_called_once()
        argumentos = self.servicos.pedido.criar_pedido.call_args.kwargs
        self.assertEqual(argumentos["data_sessao"], date(2030, 6, 15))
        self.assertEqual(argumentos["hora_inicio"], time(10))

    def test_sem_token_csrf_e_recusado(self):
        resposta = self.client.post("/submeter", data=self.DADOS_VALIDOS)
        self.assertEqual(resposta.status_code, 400)
        self.servicos.pedido.criar_pedido.assert_not_called()

    def test_campos_em_falta_sao_indicados(self):
        resposta = self.post("/submeter", {"nome": "Ana"}, follow_redirects=True)
        texto = self.texto(resposta)
        self.assertIn("Campo(s) obrigatório(s) em falta", texto)
        self.assertIn("Localização", texto)
        self.servicos.pedido.criar_pedido.assert_not_called()

    def test_tipo_de_evento_invalido_mostra_erro_em_portugues(self):
        dados = {**self.DADOS_VALIDOS, "id_tipo": "abc"}
        resposta = self.post("/submeter", dados, follow_redirects=True)
        self.assertIn("valor inválido", self.texto(resposta))
        self.servicos.pedido.criar_pedido.assert_not_called()

    def test_hora_invalida_mostra_erro_em_portugues(self):
        dados = {**self.DADOS_VALIDOS, "hora_fim": "25:99"}
        resposta = self.post("/submeter", dados, follow_redirects=True)
        self.assertIn("hora de fim indicada é inválida", self.texto(resposta))

    def test_horario_ocupado_mostra_erro(self):
        self.servicos.pedido.criar_pedido.side_effect = HorarioIndisponivelError(
            "O horário selecionado já se encontra ocupado."
        )
        resposta = self.post("/submeter", self.DADOS_VALIDOS, follow_redirects=True)
        self.assertIn("já se encontra ocupado", self.texto(resposta))

    def test_limite_de_submissoes_devolve_429(self):
        self.limite["publico"].return_value = False
        resposta = self.post("/submeter", self.DADOS_VALIDOS)
        self.assertEqual(resposta.status_code, 429)
        self.servicos.pedido.criar_pedido.assert_not_called()


class TestConsultarECancelar(BaseWebTest):
    def test_consultar_sem_codigo(self):
        resposta = self.post("/consultar", {"codigo_consulta": ""}, follow_redirects=True)
        self.assertIn("Indique o código de consulta", self.texto(resposta))

    def test_consultar_codigo_inexistente(self):
        self.servicos.pedido.consultar_por_codigo.side_effect = PedidoNaoEncontradoError(
            "Pedido com código 'ZZZZ9999' não encontrado."
        )
        resposta = self.post("/consultar", {"codigo_consulta": "ZZZZ9999"}, follow_redirects=True)
        self.assertIn("não encontrado", self.texto(resposta))

    def test_consultar_pedido_pendente_permite_cancelar(self):
        self.servicos.pedido.consultar_por_codigo.return_value = criar_pedido()
        texto = self.texto(self.post("/consultar", {"codigo_consulta": "ABCD2345"}))
        self.assertIn("Pendente", texto)
        self.assertIn("/cancelar/ABCD2345", texto)

    def test_consultar_pedido_confirmado_nao_permite_cancelar(self):
        self.servicos.pedido.consultar_por_codigo.return_value = criar_pedido(EstadoPedido.CONFIRMADA)
        texto = self.texto(self.post("/consultar", {"codigo_consulta": "ABCD2345"}))
        self.assertIn("Confirmada", texto)
        self.assertNotIn("/cancelar/ABCD2345", texto)

    def test_cancelar_com_sucesso(self):
        resposta = self.post("/cancelar/ABCD2345", follow_redirects=True)
        self.assertIn("cancelado com sucesso", self.texto(resposta))
        self.servicos.pedido.cancelar_pelo_cliente.assert_called_once_with("ABCD2345")

    def test_cancelar_pedido_confirmado_pede_contacto_com_equipa(self):
        self.servicos.pedido.cancelar_pelo_cliente.side_effect = TransicaoEstadoInvalidaError(
            "Não é possível cancelar online. Por favor, contacte a equipa diretamente."
        )
        resposta = self.post("/cancelar/ABCD2345", follow_redirects=True)
        self.assertIn("contacte a equipa", self.texto(resposta))


class TestAutenticacao(BaseWebTest):
    def setUp(self):
        super().setUp()
        self.admin = Administrador(1, "admin", "hash")

    def test_painel_sem_login_redireciona(self):
        resposta = self.client.get("/admin/")
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("/login", resposta.headers["Location"])

    def test_login_invalido_mostra_erro(self):
        self.servicos.auth.login.side_effect = CredenciaisInvalidasError("Credenciais inválidas.")
        resposta = self.post("/login", {"username": "admin", "password": "errada"})
        self.assertIn("Credenciais inválidas", self.texto(resposta))
        with self.client.session_transaction() as sessao:
            self.assertNotIn("id_admin", sessao)

    def test_login_valido_abre_sessao(self):
        self.servicos.auth.login.return_value = self.admin
        resposta = self.post("/login", {"username": "admin", "password": "password123"})
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("/admin/", resposta.headers["Location"])
        with self.client.session_transaction() as sessao:
            self.assertEqual(sessao["id_admin"], 1)

    def test_limite_de_tentativas_de_login(self):
        self.limite["auth"].return_value = False
        resposta = self.post("/login", {"username": "admin", "password": "x"})
        self.assertEqual(resposta.status_code, 429)
        self.servicos.auth.login.assert_not_called()

    def test_logout_termina_sessao(self):
        with self.client.session_transaction() as sessao:
            sessao["id_admin"] = 1
        self.post("/logout")
        with self.client.session_transaction() as sessao:
            self.assertNotIn("id_admin", sessao)

    def test_administrador_removido_perde_acesso(self):
        self.servicos.auth.obter_administrador_por_id.side_effect = AdministradorNaoEncontradoError()
        with self.client.session_transaction() as sessao:
            sessao["id_admin"] = 99
        resposta = self.client.get("/admin/")
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("/login", resposta.headers["Location"])


class TestPainelAdministracao(BaseWebTest):
    def setUp(self):
        super().setUp()
        self.servicos.auth.obter_administrador_por_id.return_value = Administrador(1, "admin", "hash")
        self.servicos.pedido.contar_pedidos_por_estado.return_value = {
            estado.value: 0 for estado in EstadoPedido
        } | {"Pendente": 2, "Confirmada": 1}
        with self.client.session_transaction() as sessao:
            sessao["id_admin"] = 1

    def detalhe_pedido(self, estado="Pendente"):
        return {
            "id_pedido": 1,
            "codigo_consulta": "ABCD2345",
            "data_sessao": date(2030, 6, 15),
            "hora_inicio": time(10),
            "hora_fim": time(12),
            "localizacao": "Faro",
            "estado": estado,
            "observacoes": None,
            "cliente_nome": "Ana Silva",
            "cliente_email": "ana@exemplo.pt",
            "cliente_telefone": "912345678",
            "tipo_evento": "Casamento",
        }

    def test_painel_mostra_pedidos_e_contactos(self):
        self.servicos.pedido.listar_pedidos_com_detalhes.return_value = [self.detalhe_pedido()]
        texto = self.texto(self.client.get("/admin/"))
        for valor in ("Ana Silva", "ana@exemplo.pt", "912345678", "ABCD2345"):
            self.assertIn(valor, texto)

    def test_painel_so_mostra_acoes_permitidas(self):
        self.servicos.pedido.listar_pedidos_com_detalhes.return_value = [
            self.detalhe_pedido("Realizada")
        ]
        texto = self.texto(self.client.get("/admin/"))
        self.assertIn('value="Em Tratamento"', texto)
        self.assertNotIn('value="Cancelada"', texto)

    def test_alterar_estado_com_sucesso(self):
        resposta = self.post("/admin/pedidos/1/estado", {"estado": "Confirmada"})
        self.assertEqual(resposta.status_code, 302)
        self.servicos.pedido.alterar_estado_equipa.assert_called_once_with(1, EstadoPedido.CONFIRMADA)

    def test_estado_desconhecido_e_recusado(self):
        self.servicos.pedido.listar_pedidos_com_detalhes.return_value = []
        resposta = self.post("/admin/pedidos/1/estado", {"estado": "Inventado"}, follow_redirects=True)
        self.assertIn("Estado de pedido inválido", self.texto(resposta))
        self.servicos.pedido.alterar_estado_equipa.assert_not_called()

    def test_confirmacao_sobreposta_mostra_erro(self):
        self.servicos.pedido.listar_pedidos_com_detalhes.return_value = []
        self.servicos.pedido.alterar_estado_equipa.side_effect = HorarioIndisponivelError(
            "Não é possível confirmar: já existe outro pedido confirmado neste horário."
        )
        resposta = self.post("/admin/pedidos/1/estado", {"estado": "Confirmada"}, follow_redirects=True)
        self.assertIn("já existe outro pedido confirmado", self.texto(resposta))

    def test_alterar_estado_sem_login_e_recusado(self):
        with self.client.session_transaction() as sessao:
            sessao.pop("id_admin")
        resposta = self.post("/admin/pedidos/1/estado", {"estado": "Confirmada"})
        self.assertEqual(resposta.status_code, 302)
        self.servicos.pedido.alterar_estado_equipa.assert_not_called()

    def test_painel_mostra_observacoes(self):
        pedido = self.detalhe_pedido() | {"observacoes": "Cerca de 120 convidados."}
        self.servicos.pedido.listar_pedidos_com_detalhes.return_value = [pedido]
        self.assertIn("Cerca de 120 convidados.", self.texto(self.client.get("/admin/")))

    def test_painel_mostra_contagens_por_estado(self):
        self.servicos.pedido.listar_pedidos_com_detalhes.return_value = []
        texto = self.texto(self.client.get("/admin/"))
        self.assertIn("?estado=Pendente", texto)
        self.assertRegex(texto, r"Todos <span>3</span>")

    def test_filtro_por_estado_e_passado_ao_servico(self):
        self.servicos.pedido.listar_pedidos_com_detalhes.return_value = []
        texto = self.texto(self.client.get("/admin/?estado=Pendente"))
        self.servicos.pedido.listar_pedidos_com_detalhes.assert_called_once_with(EstadoPedido.PENDENTE)
        self.assertIn("Sem pedidos no estado", texto)

    def test_filtro_invalido_mostra_todos(self):
        self.servicos.pedido.listar_pedidos_com_detalhes.return_value = []
        self.client.get("/admin/?estado=Inventado")
        self.servicos.pedido.listar_pedidos_com_detalhes.assert_called_once_with(None)

    def test_alterar_estado_volta_ao_mesmo_filtro(self):
        resposta = self.post("/admin/pedidos/1/estado", {"estado": "Confirmada", "filtro": "Pendente"})
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("estado=Pendente", resposta.headers["Location"])


if __name__ == "__main__":
    unittest.main()
