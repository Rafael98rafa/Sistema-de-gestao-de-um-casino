# Sistema de Gestão Operacional de um Casino Físico

Aplicação de consola em Python para gerir as operações diárias de um casino físico. Trabalho prático (TP2) da unidade curricular Ambientes de Desenvolvimento Colaborativo, Instituto Superior de Engenharia, Universidade do Algarve.

## Funcionalidades
- Gestão de utilizadores e funcionários
- Gestão de clientes e jogadores
- Gestão de jogos e mesas
- Gestão financeira e relatórios

## Requisitos
- Python 3.11 ou superior
- Base de dados: X

## Instalação
1. Clonar o repositório:
   `git clone <url-do-repositorio>`
2. Instalar as dependências:
   `pip install -r requirements.txt`
3. Criar um ficheiro `.env` na raiz do projeto:
   `DATABASE_URL=X`

## Execução
`python main.py`

## Ramos (branches)
- `main`: versão estável
- `dev`: integração
- `feature/employees`: gestão de funcionários
- `feature/customers`: gestão de clientes
- `feature/game-tables`: gestão de jogos e mesas
- `feature/finance-reports`: gestão financeira e relatórios

Fluxo de trabalho: cada elemento trabalha na sua branche, abre um Pull Request para `dev`, um colega revê e só depois é feito o merge. No final, `dev` é integrado na `main`.

## Equipa
- Martim Aquino: funcionários
- Rafael Rodrigues: clientes
- João Azul: jogos e mesas
- Vinícius Rodrigues: gestão financeira e relatórios

## Documentação
Consultar a Wiki do repositório e a pasta `docs/`.
