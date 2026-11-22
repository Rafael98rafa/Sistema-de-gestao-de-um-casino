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
    show_game(game)
    if confirm("\nDo you really want to remove this game?"):
        execute("DELETE FROM games WHERE id = ?", (game["id"],))
        print("  Game removed.")
    else:
        print("  Operation cancelled.")


def menu():
    init_db()
    run_menu("GAMES MANAGEMENT", [
        ("Register game", register_game),
        ("List all games", list_games),
        ("List available games", list_available_games),
        ("View game details", view_game),
        ("Edit game", edit_game),
        ("Remove game", remove_game),
    ], exit_label="Exit")


if __name__ == "__main__":
    menu()
