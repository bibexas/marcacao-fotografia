from marcacao_fotografia.domain.cliente import Cliente, EmailJaExisteError
from marcacao_fotografia.repositories.cliente_repository import ClienteRepository

__all__ = ["ClienteNaoEncontradoError", "ClienteService", "EmailJaExisteError"]

class ClienteNaoEncontradoError(ValueError):
    pass

class ClienteService:
    def __init__(self, cliente_repo: ClienteRepository):
        self.cliente_repo = cliente_repo

    # Criar um novo cliente
    def criar_cliente(self, nome: str, email: str, telefone: str) -> Cliente:
        email_limpo = email.strip()
        cliente_existente = self.cliente_repo.procurar_email(email_limpo)
        if cliente_existente:
            raise EmailJaExisteError(f"Já existe um cliente registado com o email '{email_limpo}'.")

        novo_cliente = Cliente(
            id_cliente=None,
            nome=nome,
            email=email_limpo,
            telefone=telefone
        )
        return self.cliente_repo.guardar_cliente(novo_cliente)

    # Obter um cliente pelo ID
    def obter_cliente_por_id(self, id_cliente: int) -> Cliente:
        cliente = self.cliente_repo.procurar_id(id_cliente)
        if not cliente:
            raise ClienteNaoEncontradoError(f"Cliente com o ID {id_cliente} não foi encontrado.")
        return cliente

    # Obter um cliente pelo email
    def obter_cliente_por_email(self, email: str) -> Cliente:
        cliente = self.cliente_repo.procurar_email(email.strip())
        if not cliente:
            raise ClienteNaoEncontradoError(f"Cliente com o email '{email}' não foi encontrado.")
        return cliente

    # Reutilizar o cliente com este email ou criar um novo (RF01)
    # Os dados de um cliente existente não são alterados a partir do formulário
    # público, para que ninguém consiga mudar o contacto de outra pessoa
    # sabendo apenas o email.
    def obter_ou_criar_cliente(self, nome: str, email: str, telefone: str) -> Cliente:
        cliente = self.cliente_repo.procurar_email(email.strip())
        if cliente:
            return cliente
        try:
            return self.criar_cliente(nome, email, telefone)
        except EmailJaExisteError:
            # Outro pedido com o mesmo email criou o cliente entre a procura e a
            # inserção (dois envios quase em simultâneo): reutiliza-se esse cliente.
            return self.obter_cliente_por_email(email)
