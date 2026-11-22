import os
import sys

# allow importing db.py and utils.py from the project root
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db import execute, fetch_all, fetch_one, init_db  # noqa: E402
from utils import (  # noqa: E402
    confirm, money, print_details, print_header, print_table,
    read_float, read_int, read_option, read_text, run_menu,
)

CATEGORIES = ["cards", "roulette", "dice", "slots", "other"]
TABLE_STATUSES = ["available", "occupied", "closed"]
MAX_TABLE_CAPACITY = 20

# tables with the game and croupier names
TABLE_QUERY = """
    SELECT t.*, g.name AS game, g.available AS game_available, e.name AS croupier
    FROM game_tables t
    JOIN games g ON g.id = t.game_id
    LEFT JOIN employees e ON e.id = t.croupier_id
"""


def get_game(game_id):
    return fetch_one("SELECT * FROM games WHERE id = ?", (game_id,))


# asks for an id and returns the game (or None)
def ask_game():
    game = get_game(read_int("Game ID", min_value=1))
    if game is None:
        print("  Game not found.")
    return game


def show_game(game):
    print_details([
        ("ID", game["id"]),
        ("Name", game["name"]),
        ("Category", game["category"]),
        ("Minimum bet", money(game["min_bet"])),
        ("Maximum bet", money(game["max_bet"])),
        ("Description", game["description"]),
        ("Available", "yes" if game["available"] else "no"),
    ])


def print_games(rows):
    print_table(
        ["ID", "Name", "Category", "Min bet", "Max bet", "Available"],
        [(g["id"], g["name"], g["category"], money(g["min_bet"]), money(g["max_bet"]),
          "yes" if g["available"] else "no") for g in rows],
    )


# the maximum bet can't be lower than the minimum
def read_bet_limits(min_default=None, max_default=None):
    min_bet = read_float("Minimum bet (EUR)", min_value=0.01, default=min_default)
    # ignore the old maximum if it is now too low
    if max_default is not None and max_default < min_bet:
        max_default = None
    max_bet = read_float("Maximum bet (EUR)", min_value=min_bet, default=max_default)
    return min_bet, max_bet


def register_game():
    print_header("REGISTER GAME")
    name = read_text("Game name")
    # game names are unique (ignoring upper/lower case)
    if fetch_one("SELECT 1 FROM games WHERE name = ? COLLATE NOCASE", (name,)):
        print("  Error: there is already a game with that name.")
        return
    category = read_option("Category", CATEGORIES)
    min_bet, max_bet = read_bet_limits()
    description = read_text("Description", required=False)

    cursor = execute(
        "INSERT INTO games (name, category, min_bet, max_bet, description) VALUES (?, ?, ?, ?, ?)",
        (name, category, min_bet, max_bet, description),
    )
    print(f"\n  Game '{name}' registered with ID {cursor.lastrowid}.")


def list_games():
    print_header("ALL GAMES")
    print_games(fetch_all("SELECT * FROM games ORDER BY name"))


def list_available_games():
    print_header("AVAILABLE GAMES")
    print_games(fetch_all("SELECT * FROM games WHERE available = 1 ORDER BY name"))


def view_game():
    print_header("GAME DETAILS")
    game = ask_game()
    if game:
        show_game(game)


def edit_game():
    print_header("EDIT GAME")
    game = ask_game()
    if game is None:
        return
    print("  (press Enter to keep the current value)")
    name = read_text("Game name", default=game["name"])
    if fetch_one("SELECT 1 FROM games WHERE name = ? COLLATE NOCASE AND id <> ?", (name, game["id"])):
        print("  Error: there is already a game with that name.")
        return
    category = read_option("Category", CATEGORIES, default=game["category"])
    min_bet, max_bet = read_bet_limits(game["min_bet"], game["max_bet"])
    description = read_text("Description", default=game["description"] or "", required=False)
    available = read_option("Available", ["yes", "no"], default="yes" if game["available"] else "no")

    execute(
        """UPDATE games SET name = ?, category = ?, min_bet = ?, max_bet = ?,
           description = ?, available = ? WHERE id = ?""",
        (name, category, min_bet, max_bet, description, 1 if available == "yes" else 0, game["id"]),
    )
    print("\n  Game updated successfully.")


def remove_game():
    print_header("REMOVE GAME")
    game = ask_game()
    if game is None:
        return
    # games used by tables can't be removed
    tables = fetch_one("SELECT COUNT(*) FROM game_tables WHERE game_id = ?", (game["id"],))[0]
    if tables:
        print(f"  This game is used by {tables} table(s) and cannot be removed.")
        print("  Tip: edit the game and mark it as not available.")
        return
    show_game(game)
    if confirm("\nDo you really want to remove this game?"):
        execute("DELETE FROM games WHERE id = ?", (game["id"],))
        print("  Game removed.")
    else:
        print("  Operation cancelled.")


# tables are chosen by their number
def ask_table():
    table = fetch_one(TABLE_QUERY + " WHERE t.number = ?", (read_int("Table number", min_value=1),))
    if table is None:
        print("  Table not found.")
    return table


def print_tables(rows):
    print_table(
        ["Number", "Game", "Capacity", "Status", "Croupier"],
        [(t["number"], t["game"], t["capacity"], t["status"], t["croupier"]) for t in rows],
    )


def register_table():
    print_header("REGISTER GAME TABLE")
    # tables can only be created for available games
    games = fetch_all("SELECT * FROM games WHERE available = 1 ORDER BY name")
    if not games:
        print("  There are no available games. Register a game first.")
        return
    number = read_int("Table number", min_value=1)
    if fetch_one("SELECT 1 FROM game_tables WHERE number = ?", (number,)):
        print(f"  Error: table {number} already exists.")
        return
    print_games(games)
    game = ask_game()
    if game is None:
        return
    if not game["available"]:
        print("  That game is not available.")
        return
    capacity = read_int("Capacity (number of players)", min_value=1, max_value=MAX_TABLE_CAPACITY)

    execute("INSERT INTO game_tables (number, game_id, capacity) VALUES (?, ?, ?)",
            (number, game["id"], capacity))
    print(f"\n  Table {number} ({game['name']}) registered.")


def list_tables():
    print_header("GAME TABLES")
    status = read_option("Show", ["all"] + TABLE_STATUSES, default="all")
    if status == "all":
        rows = fetch_all(TABLE_QUERY + " ORDER BY t.number")
    else:
        rows = fetch_all(TABLE_QUERY + " WHERE t.status = ? ORDER BY t.number", (status,))
    print()
    print_tables(rows)


def change_table_status():
    print_header("CHANGE TABLE STATUS")
    table = ask_table()
    if table is None:
        return
    print(f"  Table {table['number']} ({table['game']}) - current status: {table['status']}")
    status = read_option("New status", TABLE_STATUSES, default=table["status"])
    execute("UPDATE game_tables SET status = ? WHERE id = ?", (status, table["id"]))
    print(f"\n  Table {table['number']} is now '{status}'.")


def assign_croupier():
    print_header("ASSIGN CROUPIER TO TABLE")
    table = ask_table()
    if table is None:
        return
    # active croupiers and the tables they already have
    croupiers = fetch_all(
        """SELECT e.id, e.name,
                  (SELECT GROUP_CONCAT(number, ', ') FROM game_tables WHERE croupier_id = e.id) AS tables
           FROM employees e JOIN roles r ON r.id = e.role_id
           WHERE r.name = 'croupier' AND e.active = 1
           ORDER BY e.name"""
    )
    if not croupiers:
        print("  There are no active croupiers. Register one in the employees module.")
        return
    print(f"  Table {table['number']} - current croupier: {table['croupier'] or 'none'}\n")
    print_table(["ID", "Croupier", "Assigned tables"],
                [(c["id"], c["name"], c["tables"]) for c in croupiers])

    croupier_id = read_int("Croupier ID (0 = leave the table without croupier)", min_value=0)
    if croupier_id == 0:
        execute("UPDATE game_tables SET croupier_id = NULL WHERE id = ?", (table["id"],))
        print(f"\n  Table {table['number']} has no croupier now.")
    elif croupier_id in [c["id"] for c in croupiers]:
        execute("UPDATE game_tables SET croupier_id = ? WHERE id = ?", (croupier_id, table["id"]))
        print(f"\n  Croupier assigned to table {table['number']}.")
    else:
        print("  Invalid croupier ID.")


def remove_table():
    print_header("REMOVE GAME TABLE")
    table = ask_table()
    if table is None:
        return
    print_tables([table])
    if confirm("\nDo you really want to remove this table?"):
        execute("DELETE FROM game_tables WHERE id = ?", (table["id"],))
        print("  Table removed.")
    else:
        print("  Operation cancelled.")


def games_menu():
    run_menu("GAMES", [
        ("Register game", register_game),
        ("List all games", list_games),
        ("List available games", list_available_games),
        ("View game details", view_game),
        ("Edit game", edit_game),
        ("Remove game", remove_game),
    ])


def tables_menu():
    run_menu("GAME TABLES", [
        ("Register table", register_table),
        ("List tables (available / occupied / closed)", list_tables),
        ("Change table status", change_table_status),
        ("Assign croupier to table", assign_croupier),
        ("Remove table", remove_table),
    ])


def menu():
    init_db()
    run_menu("GAMES AND TABLES MANAGEMENT", [
        ("Games", games_menu),
        ("Tables", tables_menu),
    ], exit_label="Exit")


if __name__ == "__main__":
    menu()
