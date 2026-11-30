# Beatriz Vilaça - Fotografia

## Sistema de Marcação de Sessões Fotográficas

Sistema de gestão e acompanhamento de pedidos de marcação de sessões fotográficas desenvolvido no âmbito do projeto final da UFCD 5425. 

## Objetivo

Este sistema surge como uma necessidade para um problema existente no meu quotidiano. 
Atualmente, a gestão de marcações de sessões fotográficas é realizada de forma informal através das mensagens diretas do Instagram. 
Com a criação desta plataforma web, o processo não só se tornará mais profissional como permitirá aos clientes submeterem pedidos de agendamento e acompanharem o estado dos mesmos através de um código único de consulta. 
Para a minha equipa este sistema traz a vantagem de centralizar a gestão dos pedidos e bloqueios de agenda, facilitando a organização.

## Estrutura do projeto

```text
.
├── docs/
│   └── schema.sql                 # Esquema PostgreSQL e tipos de evento iniciais
├── scripts/
│   ├── create_admin.py            # Utilitário interativo para criar administradores
│   └── dados_demo.py              # Pedidos de demonstração em todos os estados
├── src/marcacao_fotografia/
│   ├── app.py                     # Criação e configuração da aplicação Flask
│   ├── config.py                  # Leitura das variáveis de ambiente
│   ├── database.py                # Ligação PostgreSQL e inicialização do esquema
│   ├── main.py                    # Exportação da aplicação Flask
│   ├── domain/                    # Entidades, validações e estados do domínio
│   ├── repositories/              # Operações de leitura e escrita na base de dados
│   ├── services/                  # Regras de negócio e fluxos da aplicação
│   ├── templates/                 # Páginas HTML (Jinja), públicas e de administração
│   ├── static/
│   │   ├── css/styles.css         # Folha de estilos única do site e do painel
│   │   ├── js/main.js             # Menu, tema, filtros do portefólio e horários livres
│   │   └── img/fotos/             # Fotografias do site (ver LEIA-ME.md nesta pasta)
│   ├── tests/                     # Testes unitários e de integração com mocks
│   └── web/
│       ├── auth.py                # Login, logout e proteção das rotas (login_required)
│       ├── admin.py               # Rotas e ações do painel administrativo
│       ├── fotos.py               # Encontra as fotografias reais para as molduras
│       ├── seguranca.py           # Validação CSRF e limite de requisições
│       ├── servicos.py            # Construção dos serviços e gestão da ligação
│       └── publico.py             # Rotas públicas: páginas, marcação, consulta e cancelamento
├── pyproject.toml                 # Metadados e dependências do pacote
└── requirements.txt               # Dependências fixadas
```

## Pré-requisitos

- Python 3.12+
- PostgreSQL em execução
- Uma base de dados PostgreSQL já criada
- `pip` atualizado

## Configuração

Crie um ficheiro `.env` na raiz do projeto com as seguintes variáveis:

```dotenv
DATABASE_URL=postgresql://utilizador:password@localhost:5432/nome_da_base
FLASK_SECRET_KEY=uma-chave-secreta-aleatoria
FLASK_DEBUG=false
WHATSAPP_PHONE=351123456789
```

- `DATABASE_URL` é obrigatória e contém a ligação à base de dados PostgreSQL.
- `FLASK_SECRET_KEY` é obrigatória e protege as sessões Flask.
- `FLASK_DEBUG` ativa ou desativa o modo de desenvolvimento.
- `WHATSAPP_PHONE` é opcional e define o número usado nos links de WhatsApp.

O projeto também aceita estas variáveis através do ambiente do sistema ou do ficheiro `.env`.

## Instalação

Na raiz do projeto:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

Em alternativa, pode instalar diretamente as dependências fixadas:

```powershell
python -m pip install -r requirements.txt
```

## Inicialização da base de dados

Não é necessário executar manualmente o ficheiro `docs/schema.sql`: a aplicação executa o esquema na primeira requisição que acede aos serviços.

O esquema cria:

- tabelas de clientes, tipos de evento, administradores, pedidos e limite de requisições;
- validações para horas e estados dos pedidos;
- índices para consultas de pedidos;
- os tipos de evento: `Casamento`, `Aniversário`, `Corporativo` e `Festival`.

## Criar um administrador

Com as variáveis configuradas e o ambiente ativo, execute:

```powershell
python scripts/create_admin.py
```

Introduza o username e a password quando solicitados.

## Dados de demonstração

Para experimentar o painel e a consulta sem criar pedidos à mão:

```powershell
python scripts/dados_demo.py
```

São criados 7 pedidos, um em cada estado, com códigos fáceis de lembrar:

| Código | Estado | Para mostrar |
|---|---|---|
| `AGUARDA2` | Pendente | Confirmar um pedido e cancelar pela página de consulta |
| `CONFIRM3` | Confirmada | Horário bloqueado no formulário público |
| `SOBREPO4` | Pendente | A confirmação é recusada por se sobrepor a `CONFIRM3` |
| `REALIZA5` | Realizada | Avançar para "Em Tratamento" |
| `EMTRATA6` | Em Tratamento | Avançar para "Entregue" |
| `ENTREGA7` | Entregue | Pedido concluído |
| `CANCELA8` | Cancelada | Pedido cancelado |

As datas são calculadas a partir do dia em que o script corre. Correr o script outra vez não duplica nada.
Para recomeçar do zero, use `python scripts/dados_demo.py --limpar`: apaga **todos** os pedidos e clientes
(pede confirmação), mas mantém os administradores e os tipos de evento.

## Executar a aplicação

```powershell
python -m marcacao_fotografia.app
```

Por omissão, o Flask fica disponível em `http://127.0.0.1:5000`.

Páginas principais:

- `/` - página inicial com portefólio e serviços;
- `/portfolio` - grelha de trabalhos com filtros por categoria;
- `/servicos` - pacotes, preços e extras;
- `/sobre` - apresentação da fotógrafa e detalhes do trabalho;
- `/contacto` - formulário público de marcação e consulta de pedidos;
- `/login` - início de sessão administrativa;
- `/admin/` - painel administrativo.

## Executar os testes

Com o pacote instalado no ambiente virtual:

```powershell
python -m unittest discover -s src/marcacao_fotografia/tests -t src
```

Os testes cobrem domínio, serviços, repositórios, autenticação, base de dados e rotas web (formulário, consulta, cancelamento, login e painel). Todos usam mocks: não é preciso ter o PostgreSQL a correr e a base de dados configurada nunca é alterada.