from marcacao_fotografia.domain.cliente import Cliente, EmailJaExisteError

class ClienteRepository:
    def __init__(self, conexao):
        self.conexao = conexao

    # Guardar um cliente na base de dados.
    # ON CONFLICT evita o erro da restrição UNIQUE quando dois pedidos tentam
    # criar o mesmo email ao mesmo tempo: nesse caso não se insere nada.
    def guardar_cliente(self, cliente: Cliente) -> Cliente:
        query = """
        INSERT INTO cliente (nome, email, telefone)
        VALUES (%s, %s, %s)
        ON CONFLICT (email) DO NOTHING
        RETURNING id_cliente
        """
        try:
            with self.conexao.cursor() as cursor:
                cursor.execute(query, (cliente.nome, cliente.email, cliente.telefone))
                resultado = cursor.fetchone()
            self.conexao.commit()
        except Exception:
            self.conexao.rollback()
            raise
        if resultado is None:
            raise EmailJaExisteError(f"Já existe um cliente registado com o email '{cliente.email}'.")
        novo_id = resultado["id_cliente"]
        return Cliente(id_cliente=novo_id, nome=cliente.nome, email=cliente.email, telefone=cliente.telefone)

    # Procurar um cliente pelo email
    def procurar_email(self, email: str) -> Cliente | None:
        query = "SELECT * FROM cliente WHERE email = %s"
        with self.conexao.cursor() as cursor:
            cursor.execute(query, (email.strip().casefold(),))
            linha = cursor.fetchone()
        if linha is None:
            return None

        return Cliente(
            id_cliente=linha["id_cliente"],
            nome=linha["nome"],
            email=linha["email"],
            telefone=linha["telefone"],
        )
    
    # Procurar um cliente pelo ID
    def procurar_id(self, id_cliente: int) -> Cliente | None:
        query = "SELECT * FROM cliente WHERE id_cliente = %s"
        with self.conexao.cursor() as cursor:
            cursor.execute(query, (id_cliente,))
            linha = cursor.fetchone()
        if linha is None:
            return None

        return Cliente(
            id_cliente=linha["id_cliente"],
            nome=linha["nome"],
            email=linha["email"],
            telefone=linha["telefone"],
        )