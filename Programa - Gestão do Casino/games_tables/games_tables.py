"""Games and tables module of the Casino Management System.

Manages the games (with their bet limits), the gaming tables (status and
croupier) and the game sessions played at each table: start a session,
add players, record bets and close the session.

The data is stored in the ``games``, ``game_tables``, ``game_sessions``
and ``session_players`` tables (see :mod:`core.db`).

Run it on its own with ``python games_tables/games_tables.py``.
"""

import os
import sys

# allow importing the core package from the program folder
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.db import execute, fetch_all, fetch_one, get_connection, init_db  # noqa: E402
from core.utils import (  # noqa: E402
    confirm, money, now, print_details, print_header, print_table,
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

# sessions with table, game, croupier and number of players
SESSION_QUERY = """
    SELECT s.*, t.number AS table_number, t.capacity,
           g.name AS game, g.min_bet, g.max_bet, e.name AS croupier,
           (SELECT COUNT(*) FROM session_players sp WHERE sp.session_id = s.id) AS players
    FROM game_sessions s
    JOIN game_tables t ON t.id = s.table_id
    JOIN games g ON g.id = t.game_id
    LEFT JOIN employees e ON e.id = s.croupier_id
"""


def get_game(game_id):
    """Find a game by ID.

    Args:
        game_id (int): ID of the game.

    Returns:
        sqlite3.Row or None: The game row, or None if it does not exist.
    """
    return fetch_one("SELECT * FROM games WHERE id = ?", (game_id,))


def ask_game():
    """Ask for a game ID and return that game.

    Prints a message when the game does not exist.

    Returns:
        sqlite3.Row or None: The game row, or None if it was not found.
    """
    game = get_game(read_int("Game ID", min_value=1))
    if game is None:
        print("  Game not found.")
    return game


def show_game(game):
    """Print the full details of one game.

    Args:
        game (sqlite3.Row): Game row to show.
    """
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
    """Print a list of games as a table.

    Args:
        rows (list[sqlite3.Row]): Game rows to show.
    """
    print_table(
        ["ID", "Name", "Category", "Min bet", "Max bet", "Available"],
        [(g["id"], g["name"], g["category"], money(g["min_bet"]), money(g["max_bet"]),
          "yes" if g["available"] else "no") for g in rows],
    )


def read_bet_limits(min_default=None, max_default=None):
    """Ask for the minimum and maximum bets of a game.

    The maximum bet can't be lower than the minimum. When editing, an old
    maximum lower than the new minimum is not offered as default.

    Args:
        min_default (float, optional): Current minimum bet.
        max_default (float, optional): Current maximum bet.

    Returns:
        tuple[float, float]: The minimum and maximum bets.
    """
    min_bet = read_float("Minimum bet (EUR)", min_value=0.01, default=min_default)
    # ignore the old maximum if it is now too low
    if max_default is not None and max_default < min_bet:
        max_default = None
    max_bet = read_float("Maximum bet (EUR)", min_value=min_bet, default=max_default)
    return min_bet, max_bet


def register_game():
    """Register a new game.

    Asks for the name, category, bet limits and description. Game names are
    unique (upper/lower case is ignored).
    """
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
    """List all the games, ordered by name."""
    print_header("ALL GAMES")
    print_games(fetch_all("SELECT * FROM games ORDER BY name"))


def list_available_games():
    """List only the games that are available."""
    print_header("AVAILABLE GAMES")
    print_games(fetch_all("SELECT * FROM games WHERE available = 1 ORDER BY name"))


def view_game():
    """Ask for a game ID and show the details of that game."""
    print_header("GAME DETAILS")
    game = ask_game()
    if game:
        show_game(game)


def edit_game():
    """Edit the information of a game.

    Pressing Enter keeps the current value. The name cannot belong to
    another game.
    """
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
    """Remove a game after confirmation.

    Games used by tables cannot be removed; they can be marked as not
    available instead.
    """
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


def ask_table():
    """Ask for a table number and return that table.

    Tables are chosen by their number (not by their ID).

    Returns:
        sqlite3.Row or None: The table row (with game and croupier names),
        or None if it was not found.
    """
    table = fetch_one(TABLE_QUERY + " WHERE t.number = ?", (read_int("Table number", min_value=1),))
    if table is None:
        print("  Table not found.")
    return table


def print_tables(rows):
    """Print a list of tables as a table.

    Args:
        rows (list[sqlite3.Row]): Table rows from ``TABLE_QUERY``.
    """
    print_table(
        ["Number", "Game", "Capacity", "Status", "Croupier"],
        [(t["number"], t["game"], t["capacity"], t["status"], t["croupier"]) for t in rows],
    )


def register_table():
    """Register a new gaming table.

    Tables can only be created for available games. The table number must
    be unique and the capacity goes from 1 to ``MAX_TABLE_CAPACITY``.
    """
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
    """List all the tables, or only the ones with a chosen status."""
    print_header("GAME TABLES")
    status = read_option("Show", ["all"] + TABLE_STATUSES, default="all")
    if status == "all":
        rows = fetch_all(TABLE_QUERY + " ORDER BY t.number")
    else:
        rows = fetch_all(TABLE_QUERY + " WHERE t.status = ? ORDER BY t.number", (status,))
    print()
    print_tables(rows)


def change_table_status():
    """Change the status of a table (available, occupied or closed).

    Tables with an open session can't change status: the session must be
    closed first.
    """
    print_header("CHANGE TABLE STATUS")
    table = ask_table()
    if table is None:
        return
    if has_open_session(table["id"]):
        print(f"  Table {table['number']} has an open session. Close the session first.")
        return
    print(f"  Table {table['number']} ({table['game']}) - current status: {table['status']}")
    status = read_option("New status", TABLE_STATUSES, default=table["status"])
    execute("UPDATE game_tables SET status = ? WHERE id = ?", (status, table["id"]))
    print(f"\n  Table {table['number']} is now '{status}'.")


def assign_croupier():
    """Assign an active croupier to a table, or leave it without croupier."""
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
    """Remove a table after confirmation.

    Tables with game sessions in their history cannot be removed; they can
    be closed instead.
    """
    print_header("REMOVE GAME TABLE")
    table = ask_table()
    if table is None:
        return
    # keep the history of the sessions
    if fetch_one("SELECT 1 FROM game_sessions WHERE table_id = ?", (table["id"],)):
        print("  This table has game sessions in its history and cannot be removed.")
        print("  Tip: change its status to 'closed' instead.")
        return
    print_tables([table])
    if confirm("\nDo you really want to remove this table?"):
        execute("DELETE FROM game_tables WHERE id = ?", (table["id"],))
        print("  Table removed.")
    else:
        print("  Operation cancelled.")


def has_open_session(table_id):
    """Check if a table has an open game session.

    Args:
        table_id (int): ID of the table.

    Returns:
        bool: True if there is an open session at the table.
    """
    return fetch_one("SELECT 1 FROM game_sessions WHERE table_id = ? AND status = 'open'",
                     (table_id,)) is not None


def print_sessions(rows):
    """Print a list of game sessions as a table.

    Args:
        rows (list[sqlite3.Row]): Session rows from ``SESSION_QUERY``.
    """
    print_table(
        ["ID", "Table", "Game", "Croupier", "Start", "End", "Players", "Status"],
        [(s["id"], s["table_number"], s["game"], s["croupier"], s["start_time"],
          s["end_time"], s["players"], s["status"]) for s in rows],
    )


def get_players(session_id):
    """Return the players of a session, with their names.

    Args:
        session_id (int): ID of the session.

    Returns:
        list[sqlite3.Row]: The players, ordered by name.
    """
    return fetch_all(
        """SELECT sp.*, c.name FROM session_players sp
           JOIN customers c ON c.id = sp.customer_id
           WHERE sp.session_id = ? ORDER BY c.name""",
        (session_id,),
    )


def print_players(players):
    """Print the players of a session with their bets, winnings and result.

    Args:
        players (list[sqlite3.Row]): Player rows from :func:`get_players`.
    """
    print_table(
        ["Customer ID", "Name", "Total bet", "Total won", "Result"],
        [(p["customer_id"], p["name"], money(p["total_bet"]), money(p["total_won"]),
          money(p["total_won"] - p["total_bet"])) for p in players],
    )


def ask_open_session():
    """Show the open sessions and ask the user to choose one.

    Returns:
        sqlite3.Row or None: The chosen session, or None if there are no
        open sessions or the ID is not one of them.
    """
    sessions = fetch_all(SESSION_QUERY + " WHERE s.status = 'open' ORDER BY s.id")
    if not sessions:
        print("  There are no open sessions.")
        return None
    print_sessions(sessions)
    session_id = read_int("Session ID", min_value=1)
    for session in sessions:
        if session["id"] == session_id:
            return session
    print("  Invalid session: choose one of the open sessions above.")
    return None


def start_session():
    """Start a game session at a table.

    The table must be available, its game must be available and it must
    have a croupier. The table becomes occupied.
    """
    print_header("START GAME SESSION")
    table = ask_table()
    if table is None:
        return
    if table["status"] != "available":
        print(f"  Table {table['number']} is {table['status']}. Only available tables can start a session.")
        return
    if not table["game_available"]:
        print(f"  The game '{table['game']}' is not available at the moment.")
        return
    if table["croupier_id"] is None:
        print("  This table has no croupier. Assign a croupier first.")
        return

    with get_connection() as conn:
        # create the session and mark the table as occupied
        cursor = conn.execute(
            "INSERT INTO game_sessions (table_id, croupier_id, start_time) VALUES (?, ?, ?)",
            (table["id"], table["croupier_id"], now()),
        )
        conn.execute("UPDATE game_tables SET status = 'occupied' WHERE id = ?", (table["id"],))
    print(f"\n  Session {cursor.lastrowid} started at table {table['number']} "
          f"({table['game']}) with croupier {table['croupier']}.")


def add_player():
    """Add a customer to an open session.

    Only active customers can play, the capacity of the table is respected
    and a customer can only join the same session once.
    """
    print_header("ADD PLAYER TO SESSION")
    session = ask_open_session()
    if session is None:
        return
    # respect the capacity of the table
    if session["players"] >= session["capacity"]:
        print(f"  The table is full ({session['capacity']} players).")
        return
    customer = fetch_one("SELECT * FROM customers WHERE id = ?",
                         (read_int("Customer ID", min_value=1),))
    if customer is None:
        print("  Customer not found.")
        return
    # only active customers can play
    if customer["status"] != "active":
        print(f"  {customer['name']} cannot play: the customer is {customer['status']}.")
        return
    if fetch_one("SELECT 1 FROM session_players WHERE session_id = ? AND customer_id = ?",
                 (session["id"], customer["id"])):
        print(f"  {customer['name']} is already playing in this session.")
        return

    execute("INSERT INTO session_players (session_id, customer_id) VALUES (?, ?)",
            (session["id"], customer["id"]))
    print(f"\n  {customer['name']} joined session {session['id']} (table {session['table_number']}).")


def record_bet():
    """Record a bet of a player in an open session.

    The bet must respect the limits of the game. The amount bet and the
    amount won are added to the totals of the player.
    """
    print_header("RECORD BET")
    session = ask_open_session()
    if session is None:
        return
    players = get_players(session["id"])
    if not players:
        print("  This session has no players yet.")
        return
    print()
    print_players(players)
    customer_id = read_int("Customer ID", min_value=1)
    # the customer must be playing in this session
    player = next((p for p in players if p["customer_id"] == customer_id), None)
    if player is None:
        print("  That customer is not playing in this session.")
        return

    # the bet must respect the limits of the game
    bet = read_float(f"Amount bet ({money(session['min_bet'])} to {money(session['max_bet'])})",
                     min_value=session["min_bet"], max_value=session["max_bet"])
    won = read_float("Amount won (0 if the bet was lost)", min_value=0)
    execute(
        """UPDATE session_players
           SET total_bet = ROUND(total_bet + ?, 2), total_won = ROUND(total_won + ?, 2)
           WHERE id = ?""",
        (bet, won, player["id"]),
    )
    print(f"\n  Bet recorded. Result for {player['name']}: {money(won - bet)}")


def close_session():
    """Close an open session, free the table and show the session totals."""
    print_header("CLOSE GAME SESSION")
    session = ask_open_session()
    if session is None:
        return
    if not confirm(f"Close session {session['id']} at table {session['table_number']}?"):
        print("  Operation cancelled.")
        return

    with get_connection() as conn:
        # close the session and free the table
        conn.execute("UPDATE game_sessions SET status = 'closed', end_time = ? WHERE id = ?",
                     (now(), session["id"]))
        conn.execute("UPDATE game_tables SET status = 'available' WHERE id = ?", (session["table_id"],))
    # totals of the session
    totals = fetch_one(
        """SELECT COALESCE(SUM(total_bet), 0) AS bet, COALESCE(SUM(total_won), 0) AS won
           FROM session_players WHERE session_id = ?""",
        (session["id"],),
    )
    print(f"\n  Session {session['id']} closed.")
    print_details([
        ("Total bet", money(totals["bet"])),
        ("Paid to players", money(totals["won"])),
        ("House result", money(totals["bet"] - totals["won"])),
    ])


def list_sessions():
    """List all the sessions, or only the open or closed ones, newest first."""
    print_header("GAME SESSIONS")
    status = read_option("Show", ["all", "open", "closed"], default="all")
    if status == "all":
        rows = fetch_all(SESSION_QUERY + " ORDER BY s.id DESC")
    else:
        rows = fetch_all(SESSION_QUERY + " WHERE s.status = ? ORDER BY s.id DESC", (status,))
    print()
    print_sessions(rows)


def view_session():
    """Ask for a session ID and show its details and players."""
    print_header("SESSION DETAILS")
    session = fetch_one(SESSION_QUERY + " WHERE s.id = ?", (read_int("Session ID", min_value=1),))
    if session is None:
        print("  Session not found.")
        return
    print_details([
        ("Session", session["id"]),
        ("Table", session["table_number"]),
        ("Game", session["game"]),
        ("Croupier", session["croupier"]),
        ("Start", session["start_time"]),
        ("End", session["end_time"]),
        ("Status", session["status"]),
    ])
    print("\n  Players:")
    print_players(get_players(session["id"]))


def games_menu():
    """Show the games menu."""
    run_menu("GAMES", [
        ("Register game", register_game),
        ("List all games", list_games),
        ("List available games", list_available_games),
        ("View game details", view_game),
        ("Edit game", edit_game),
        ("Remove game", remove_game),
    ])


def tables_menu():
    """Show the game tables menu."""
    run_menu("GAME TABLES", [
        ("Register table", register_table),
        ("List tables (available / occupied / closed)", list_tables),
        ("Change table status", change_table_status),
        ("Assign croupier to table", assign_croupier),
        ("Remove table", remove_table),
    ])


def sessions_menu():
    """Show the game sessions menu."""
    run_menu("GAME SESSIONS", [
        ("Start session", start_session),
        ("Add player to session", add_player),
        ("Record bet", record_bet),
        ("Close session", close_session),
        ("List sessions", list_sessions),
        ("View session details", view_session),
    ])


def menu():
    """Show the games and tables menu (creates the database if needed)."""
    init_db()
    run_menu("GAMES AND TABLES MANAGEMENT", [
        ("Games", games_menu),
        ("Tables", tables_menu),
        ("Game sessions", sessions_menu),
    ], exit_label="Exit")


if __name__ == "__main__":
    menu()
