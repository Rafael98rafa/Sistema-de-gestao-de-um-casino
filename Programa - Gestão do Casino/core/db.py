"""Database module of the Casino Management System.

Creates and accesses the SQLite database used by every module of the
system. The database file ``casino.db`` is created automatically in the
program folder the first time :func:`init_db` runs; to start with an empty
database just delete that file.

Run it on its own with ``python core/db.py`` to create the database.
"""

import os
import sqlite3
from contextlib import contextmanager

# the database file is created in the program folder (the parent of core/)
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "casino.db")

# roles created in a new database
DEFAULT_ROLES = (
    ("admin", "System administrator with full access"),
    ("manager", "Casino manager"),
    ("employee", "General staff (cashier, reception, security)"),
    ("croupier", "Runs the games at the gaming tables"),
)

SCHEMA = """
-- employees module
CREATE TABLE IF NOT EXISTS roles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    description TEXT
);

CREATE TABLE IF NOT EXISTS role_permissions (
    role_id    INTEGER NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission TEXT    NOT NULL,
    PRIMARY KEY (role_id, permission)
);

CREATE TABLE IF NOT EXISTS employees (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    phone         TEXT,
    role_id       INTEGER NOT NULL REFERENCES roles(id),
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    salary        REAL    NOT NULL DEFAULT 0,
    hire_date     TEXT    NOT NULL,
    active        INTEGER NOT NULL DEFAULT 1
);

-- customers module
CREATE TABLE IF NOT EXISTS customers (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL,
    tax_id     TEXT    NOT NULL UNIQUE,
    email      TEXT    NOT NULL UNIQUE,
    phone      TEXT,
    birth_date TEXT    NOT NULL,
    balance    REAL    NOT NULL DEFAULT 0,
    status     TEXT    NOT NULL DEFAULT 'active'
               CHECK (status IN ('active', 'suspended', 'blocked', 'inactive')),
    created_at TEXT    NOT NULL
);

-- games and tables module
CREATE TABLE IF NOT EXISTS games (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    category    TEXT    NOT NULL,
    min_bet     REAL    NOT NULL,
    max_bet     REAL    NOT NULL,
    description TEXT,
    available   INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS game_tables (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    number      INTEGER NOT NULL UNIQUE,
    game_id     INTEGER NOT NULL REFERENCES games(id),
    capacity    INTEGER NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'available'
                CHECK (status IN ('available', 'occupied', 'closed')),
    croupier_id INTEGER REFERENCES employees(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS game_sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    table_id    INTEGER NOT NULL REFERENCES game_tables(id),
    croupier_id INTEGER REFERENCES employees(id) ON DELETE SET NULL,
    start_time  TEXT    NOT NULL,
    end_time    TEXT,
    status      TEXT    NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed'))
);

CREATE TABLE IF NOT EXISTS session_players (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  INTEGER NOT NULL REFERENCES game_sessions(id),
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    total_bet   REAL    NOT NULL DEFAULT 0,
    total_won   REAL    NOT NULL DEFAULT 0,
    UNIQUE (session_id, customer_id)
);

-- finance and reports module
CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER REFERENCES customers(id),
    type        TEXT    NOT NULL
                CHECK (type IN ('deposit', 'withdrawal', 'chip_purchase', 'chip_exchange')),
    amount      REAL    NOT NULL CHECK (amount > 0),
    status      TEXT    NOT NULL DEFAULT 'completed'
                CHECK (status IN ('completed', 'cancelled')),
    description TEXT,
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS expenses (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    category     TEXT    NOT NULL,
    amount       REAL    NOT NULL CHECK (amount > 0),
    description  TEXT,
    expense_date TEXT    NOT NULL
);
"""


@contextmanager
def get_connection():
    """Open a connection to the database inside a ``with`` block.

    The connection returns rows that can be read like dictionaries
    (``row["name"]``) and has foreign keys turned on. At the end of the
    block the changes are committed; if an error happens they are rolled
    back and the error is raised again. The connection is always closed.

    Use it when several statements must be saved together::

        with get_connection() as conn:
            conn.execute(...)
            conn.execute(...)

    Yields:
        sqlite3.Connection: The open connection.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # rows can be read like dictionaries: row["name"]
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_one(query, params=()):
    """Run a ``SELECT`` query and return the first row.

    Args:
        query (str): SQL query with ``?`` placeholders.
        params (tuple, optional): Values for the placeholders.

    Returns:
        sqlite3.Row or None: The first row, or None if there are no rows.
    """
    with get_connection() as conn:
        return conn.execute(query, params).fetchone()


def fetch_all(query, params=()):
    """Run a ``SELECT`` query and return all the rows.

    Args:
        query (str): SQL query with ``?`` placeholders.
        params (tuple, optional): Values for the placeholders.

    Returns:
        list[sqlite3.Row]: The rows found (empty list if there are none).
    """
    with get_connection() as conn:
        return conn.execute(query, params).fetchall()


def execute(query, params=()):
    """Run an ``INSERT``, ``UPDATE`` or ``DELETE`` statement and save it.

    Args:
        query (str): SQL statement with ``?`` placeholders.
        params (tuple, optional): Values for the placeholders.

    Returns:
        sqlite3.Cursor: The cursor, useful to read ``lastrowid`` (ID of the
        new row) or ``rowcount`` (number of rows changed).
    """
    with get_connection() as conn:
        return conn.execute(query, params)


def init_db():
    """Create the tables (if they don't exist) and the default roles.

    It is safe to call it many times: existing tables and roles are kept.
    """
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT OR IGNORE INTO roles (name, description) VALUES (?, ?)",
            DEFAULT_ROLES,
        )


if __name__ == "__main__":
    init_db()
    print(f"Database ready: {DB_PATH}")
