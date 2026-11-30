from dataclasses import dataclass

class DadosClienteInvalidos(ValueError):
    pass

class EmailJaExisteError(ValueError):
    pass

# Tamanhos máximos definidos no esquema da base de dados
TAMANHO_MAX_NOME = 100
TAMANHO_MAX_EMAIL = 100
TAMANHO_MAX_TELEFONE = 20

@dataclass(frozen=True)
class Cliente:
    id_cliente: int | None
    nome: str
    email: str
    telefone: str

    def __post_init__(self):
        nome_limpo = self.nome.strip()
        email_limpo = self.email.strip().casefold()
        # Aceitar formatos comuns como "+351 912 345 678" ou "912-345-678"
        telefone_limpo = "".join(
            caracter for caracter in self.telefone.strip().lstrip("+")
            if caracter not in " -"
        )

        # Validar os dados do cliente
        if not nome_limpo:
            raise DadosClienteInvalidos("O nome não pode estar vazio.")
        if len(nome_limpo) > TAMANHO_MAX_NOME:
            raise DadosClienteInvalidos(
                f"O nome não pode ter mais de {TAMANHO_MAX_NOME} caracteres."
            )
        if not email_limpo or "@" not in email_limpo or "." not in email_limpo.split("@")[-1]:
            raise DadosClienteInvalidos("O email fornecido é inválido.")
        if len(email_limpo) > TAMANHO_MAX_EMAIL:
            raise DadosClienteInvalidos(
                f"O email não pode ter mais de {TAMANHO_MAX_EMAIL} caracteres."
            )
        if (
            not telefone_limpo
            or not telefone_limpo.isdigit()
            or len(telefone_limpo) > TAMANHO_MAX_TELEFONE
        ):
            raise DadosClienteInvalidos("O telefone fornecido é inválido.")

        # Atribuir os valores limpos aos atributos do objeto
        object.__setattr__(self, "nome", nome_limpo)
        object.__setattr__(self, "email", email_limpo)
        object.__setattr__(self, "telefone", telefone_limpo)