from dataclasses import replace

from marcacao_fotografia.domain.pedido import HorarioIndisponivelError, Pedido
from marcacao_fotografia.domain.estado_pedido import EstadoPedido


class PedidoRepository:

    def __init__(self, conexao):
        self.conexao = conexao

    # Converter uma linha da base de dados num objeto Pedido
    def linha_para_pedido(self, linha: dict) -> Pedido:
        return Pedido(
            id_pedido=linha["id_pedido"],
            codigo_consulta=linha["codigo_consulta"],
            data_sessao=linha["data_sessao"],
            hora_inicio=linha["hora_inicio"],
            hora_fim=linha["hora_fim"],
            localizacao=linha["localizacao"],
            duracao=linha["duracao"],
            estado=EstadoPedido(linha["estado"]),
            observacoes=linha["observacoes"],
            id_cliente=linha["id_cliente"],
            id_tipo=linha["id_tipo"],
        )

    # Consulta única de sobreposição com pedidos confirmados (RF12.3, RF14, RF17)
    @staticmethod
    def _procurar_sobreposicao(cursor, data_sessao, hora_inicio, hora_fim, ignorar_id=None) -> bool:
        query = """
        SELECT 1 FROM pedido
        WHERE data_sessao = %s
            AND estado = %s
            AND hora_inicio < %s
            AND hora_fim > %s
        """
        parametros = [data_sessao, EstadoPedido.CONFIRMADA.value, hora_fim, hora_inicio]
        if ignorar_id is not None:
            query += " AND id_pedido <> %s"
            parametros.append(ignorar_id)
        query += " LIMIT 1"
        cursor.execute(query, tuple(parametros))
        return cursor.fetchone() is not None

    # Bloquear a data até ao fim da transação, para que duas confirmações
    # simultâneas no mesmo dia não passem ambas na verificação (RNF02)
    @staticmethod
    def _bloquear_data(cursor, data_sessao) -> None:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (data_sessao.isoformat(),))

    # Garantir que um pedido confirmado não se sobrepõe a outro
    def _validar_confirmacao(self, cursor, pedido: Pedido) -> None:
        if pedido.estado != EstadoPedido.CONFIRMADA:
            return
        self._bloquear_data(cursor, pedido.data_sessao)
        if self._procurar_sobreposicao(
            cursor, pedido.data_sessao, pedido.hora_inicio, pedido.hora_fim, pedido.id_pedido
        ):
            raise HorarioIndisponivelError("Já existe outro pedido confirmado neste horário.")

    # Guardar um pedido na base de dados
    def guardar_pedido(self, pedido: Pedido) -> Pedido:
        query = """
        INSERT INTO pedido (codigo_consulta, data_sessao, hora_inicio, hora_fim, localizacao, duracao, estado, observacoes, id_cliente, id_tipo)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id_pedido
        """
        try:
            with self.conexao.cursor() as cursor:
                self._validar_confirmacao(cursor, pedido)
                cursor.execute(
                    query,
                    (
                        pedido.codigo_consulta,
                        pedido.data_sessao,
                        pedido.hora_inicio,
                        pedido.hora_fim,
                        pedido.localizacao,
                        pedido.duracao,
                        pedido.estado.value,
                        pedido.observacoes,
                        pedido.id_cliente,
                        pedido.id_tipo,
                    ),
                )
                novo_id = cursor.fetchone()["id_pedido"]
            self.conexao.commit()
        except Exception:
            self.conexao.rollback()
            raise

        return replace(pedido, id_pedido=novo_id)

    # Procurar um pedido pelo código de consulta
    def procurar_codigo(self, codigo_consulta: str) -> Pedido | None:
        query = "SELECT * FROM pedido WHERE codigo_consulta = %s"
        with self.conexao.cursor() as cursor:
            cursor.execute(query, (codigo_consulta.strip(),))
            linha = cursor.fetchone()
        if linha is None:
            return None

        return self.linha_para_pedido(linha)

    # Procurar um pedido pelo ID
    def procurar_id(self, id_pedido: int) -> Pedido | None:
        query = "SELECT * FROM pedido WHERE id_pedido = %s"
        with self.conexao.cursor() as cursor:
            cursor.execute(query, (id_pedido,))
            linha = cursor.fetchone()
        if linha is None:
            return None

        return self.linha_para_pedido(linha)

    # Listar os pedidos com os dados do cliente e do tipo de evento,
    # opcionalmente só os de um estado (usa o índice idx_pedido_estado)
    def listar_com_detalhes(self, estado: EstadoPedido | None = None) -> list[dict]:
        query = """
        SELECT
            p.id_pedido,
            p.codigo_consulta,
            p.data_sessao,
            p.hora_inicio,
            p.hora_fim,
            p.localizacao,
            p.estado,
            p.observacoes,
            c.nome AS cliente_nome,
            c.email AS cliente_email,
            c.telefone AS cliente_telefone,
            t.tipo AS tipo_evento
        FROM pedido p
        JOIN cliente c ON c.id_cliente = p.id_cliente
        JOIN tipo_evento t ON t.id_tipo = p.id_tipo
        """
        parametros = ()
        if estado is not None:
            query += " WHERE p.estado = %s"
            parametros = (estado.value,)
        query += " ORDER BY p.data_sessao, p.hora_inicio"
        with self.conexao.cursor() as cursor:
            cursor.execute(query, parametros)
            return cursor.fetchall()

    # Contar os pedidos de cada estado, para os filtros do painel
    def contar_por_estado(self) -> dict[str, int]:
        query = "SELECT estado, COUNT(*) AS total FROM pedido GROUP BY estado"
        with self.conexao.cursor() as cursor:
            cursor.execute(query)
            linhas = cursor.fetchall()
        return {linha["estado"]: linha["total"] for linha in linhas}

    # Verificar se existe sobreposição com pedidos confirmados
    def existe_sobreposicao(
        self,
        data_sessao,
        hora_inicio,
        hora_fim,
        ignorar_id: int | None = None,
    ) -> bool:
        with self.conexao.cursor() as cursor:
            return self._procurar_sobreposicao(cursor, data_sessao, hora_inicio, hora_fim, ignorar_id)

    # Listar todos os pedidos confirmados por data
    def listar_confirmados_por_data(self, data_sessao) -> list[Pedido]:
        query = """
        SELECT * FROM pedido
        WHERE data_sessao = %s AND estado = %s
        ORDER BY hora_inicio
        """
        with self.conexao.cursor() as cursor:
            cursor.execute(query, (data_sessao, EstadoPedido.CONFIRMADA.value))
            linhas = cursor.fetchall()

        return [self.linha_para_pedido(linha) for linha in linhas]

    # Atualizar um pedido na base de dados
    def atualizar(self, pedido: Pedido) -> Pedido:
        query = """
        UPDATE pedido
        SET data_sessao = %s, hora_inicio = %s, hora_fim = %s,
            localizacao = %s, duracao = %s, estado = %s,
            observacoes = %s, id_cliente = %s, id_tipo = %s
        WHERE id_pedido = %s
        """
        try:
            with self.conexao.cursor() as cursor:
                self._validar_confirmacao(cursor, pedido)
                cursor.execute(
                    query,
                    (
                        pedido.data_sessao,
                        pedido.hora_inicio,
                        pedido.hora_fim,
                        pedido.localizacao,
                        pedido.duracao,
                        pedido.estado.value,
                        pedido.observacoes,
                        pedido.id_cliente,
                        pedido.id_tipo,
                        pedido.id_pedido,
                    ),
                )
                if cursor.rowcount != 1:
                    raise ValueError(f"Pedido com ID {pedido.id_pedido} não encontrado.")
            self.conexao.commit()
        except Exception:
            self.conexao.rollback()
            raise
        return pedido
