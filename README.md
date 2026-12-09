# Casino Management System

Console application in **Python** to manage a casino: employees, customers,
games and tables, finances and reports. Data is stored in a local **SQLite**
database.

Project for the course unit *Ambientes de Desenvolvimento Colaborativo* (ADC),
Instituto Superior de Engenharia, Universidade do Algarve.

The repository has two parts:

| Folder                          | Content                                          |
| ------------------------------- | ------------------------------------------------ |
| `Programa - Gestão do Casino/`  | The Python application (TP2)                     |
| `Site - Gestão do Casino/`      | Website that presents the application (TP3)      |

---

## Team

| Member             | Module                         | Branch                    | Folder              |
| ------------------ | ------------------------------ | ------------------------- | ------------------- |
| Martim Aquino      | Employees and access control   | `feature/employees`       | `employees/`        |
| Rafael Rodrigues   | Customers and players          | `feature/customers`       | `customers/`        |
| João Azul          | Games and tables               | `feature/games-tables`    | `games_tables/`     |
| Vinícius Rodrigues | Finance and reports            | `feature/finance-reports` | `finance_reports/`  |

---

## Features

**Employees and access control**
- Register, list, view, edit and remove employees
- Manage roles: admin, manager, employee, croupier (and custom roles)
- Login with hashed passwords (PBKDF2-SHA256)
- Access permissions per role

**Customers and players**
- Register, list, view, edit, delete or deactivate customers (adults only)
- Search by name, ID or tax ID
- Customer status: active, suspended, blocked, inactive
- Balance, financial information and activity history of each player

**Games and tables**
- Register, list, edit and remove games
- Register tables, change their status (available, occupied, closed)
- Assign croupiers to tables
- Game sessions: start, add players, record bets, close

**Finance and reports**
- Deposits, withdrawals, chip purchase and chip exchange
- Transaction history and cancellation
- Casino expenses
- Revenue and expenses, financial report (saved to
  `Programa - Gestão do Casino/reports/`),
  game statistics and casino summary

---

## Project structure

All the code is inside the folder `Programa - Gestão do Casino/`:

```
Programa - Gestão do Casino/
├── main.py                      # entry point: login and main menu
├── core/                        # code shared by every module
│   ├── db.py                    # SQLite database: schema and queries
│   └── utils.py                 # console helpers: input, tables, menus
├── employees/
│   └── employees.py             # employees, roles, permissions and login
├── customers/
│   └── customers.py             # customers (players), status and balance
├── games_tables/
│   └── games_tables.py          # games, tables, croupiers and sessions
└── finance_reports/
    └── finance_reports.py       # transactions, expenses and reports
```

Every module, function and package is documented with docstrings
(Google style). Use `help()` in Python or `py -m pydoc <module>` to read them.

---

## Requirements

- Python 3.8 or newer
- No external libraries: only the Python standard library is used
  (`sqlite3`, `hashlib`, `getpass`, ...)

---

## How to run

```bash
git clone <repository-url>
cd "<repository-folder>/Programa - Gestão do Casino"
python main.py
```

> On Windows, if `python` does not work, use `py main.py`.

On the first run the database is created and a default administrator is added:

| Username | Password   |
| -------- | ---------- |
| `admin`  | `admin123` |

Change this password after the first login (option *Change my password*).

Each module can also be run on its own:

```bash
python employees/employees.py
python customers/customers.py
python games_tables/games_tables.py
python finance_reports/finance_reports.py
```

---

## Database

SQLite file `casino.db`, created automatically by `core/db.py` in the
`Programa - Gestão do Casino/` folder.
To start with an empty database, just delete the file.

| Table              | Module    | Content                                    |
| ------------------ | --------- | ------------------------------------------ |
| `roles`            | Employees | Roles (admin, manager, employee, croupier) |
| `role_permissions` | Employees | Permissions of each role                   |
| `employees`        | Employees | Employees and login data                   |
| `customers`        | Customers | Customers, balance and status              |
| `games`            | Games     | Games and bet limits                       |
| `game_tables`      | Games     | Tables, status and croupier                |
| `game_sessions`    | Games     | Sessions played at each table              |
| `session_players`  | Games     | Players of a session, bets and winnings    |
| `transactions`     | Finance   | Deposits, withdrawals and chip operations  |
| `expenses`         | Finance   | Casino expenses                            |



---

## Roles and permissions

| Permission         | admin | manager | employee | croupier |
| ------------------ | :---: | :-----: | :------: | :------: |
| `employees.view`   |  ✔    |   ✔     |          |          |
| `employees.manage` |  ✔    |   ✔     |          |          |
| `roles.manage`     |  ✔    |         |          |          |
| `customers.manage` |  ✔    |   ✔     |    ✔     |          |
| `games.manage`     |  ✔    |   ✔     |          |    ✔     |
| `finance.manage`   |  ✔    |   ✔     |    ✔     |          |

The admin always has every permission. The other roles can be changed in
*Employees -> Manage roles and permissions*.

---

## Main business rules

- Customers must be at least 18 years old; tax ID and email are unique.
- Only **active** customers can make transactions or play.
- A customer balance can never be negative.
- Customers with balance or history can only be deactivated, not deleted.
- A session can only start at an available table with a croupier.
- Gaming revenue = total bets − amount paid to players.
- The last active administrator cannot be removed or deactivated.

---

## Website (TP3)

Website built with [Docusaurus](https://docusaurus.io/), in
`Site - Gestão do Casino/website/`. Requires Node.js 20 or newer.

```
website/
├── docusaurus.config.ts   # site settings
├── docs/                  # documentation pages (Markdown)
└── src/pages/index.tsx    # home page
```

```bash
cd "Site - Gestão do Casino/website"
npm install
npm start
```

---

## Git workflow

- `main` – stable version
- `dev` – integration of the finished features
- `feature/<module>` – one branch per team member

Each member works on their own feature branch, commits regularly and opens a
**pull request** to `dev` when the module is finished. Commit messages
follow the *Conventional Commits* style, e.g.:

```
feat(customers): add customer registration, listing and details
```
