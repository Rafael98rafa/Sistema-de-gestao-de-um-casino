"""Customers module of the Casino Management System.

Manages the casino customers (players): registration, listing, details,
search, editing, deactivation/removal, status management, financial
information and activity history. The data is stored in the
``customers`` table of the SQLite database (see :mod:`core.db`) and the
console helpers (input, tables, menus) come from :mod:`core.utils`.

Run it on its own with ``python customers/customers.py``.
"""

import os
import sys
from datetime import date, datetime

# allow importing the core package from the program folder
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.db import execute, fetch_all, fetch_one, init_db  # noqa: E402
from core.utils import (  # noqa: E402
    DATE_FORMAT, confirm, money, now, print_details, print_header, print_table,
    read_date, read_email, read_int, read_option, read_text, run_menu,
)

MIN_AGE = 18
STATUSES = ["active", "suspended", "blocked", "inactive"]


def calculate_age(birth_date):
    """Calculate the age in years from a birth date.

    Args:
        birth_date (str): Birth date in the ``YYYY-MM-DD`` format.

    Returns:
        int: Number of full years since the birth date.
    """
    born = datetime.strptime(birth_date, DATE_FORMAT).date()
    current = date.today()
    # minus 1 if the birthday hasn't happened yet this year
    return current.year - born.year - ((current.month, current.day) < (born.month, born.day))


def read_tax_id(default=None):
    """Ask for the tax ID (NIF) until a valid one is typed.

    Args:
        default (str, optional): Value used when the user just presses Enter.

    Returns:
        str: A tax ID with exactly 9 digits.
    """
    while True:
        tax_id = read_text("Tax ID (NIF, 9 digits)", default=default)
        if tax_id.isdigit() and len(tax_id) == 9:
            return tax_id
        print("  The tax ID must have exactly 9 digits.")


def read_birth_date(default=None):
    """Ask for a birth date until it belongs to an adult.

    Customers must be at least ``MIN_AGE`` years old (and at most 120).

    Args:
        default (str, optional): Value used when the user just presses Enter.

    Returns:
        str: A valid birth date in the ``YYYY-MM-DD`` format.
    """
    while True:
        birth_date = read_date("Birth date", default=default)
        age = calculate_age(birth_date)
        if MIN_AGE <= age <= 120:
            return birth_date
        print(f"  Invalid birth date: customers must be at least {MIN_AGE} years old.")


def get_customer(customer_id):
    """Find a customer by ID.

    Args:
        customer_id (int): ID of the customer.

    Returns:
        sqlite3.Row or None: The customer row, or None if it does not exist.
    """
    return fetch_one("SELECT * FROM customers WHERE id = ?", (customer_id,))


def ask_customer():
    """Ask for a customer ID and return that customer.

    Prints a message when the customer does not exist.

    Returns:
        sqlite3.Row or None: The customer row, or None if it was not found.
    """
    customer = get_customer(read_int("Customer ID", min_value=1))
    if customer is None:
        print("  Customer not found.")
    return customer


def show_customer(customer):
    """Print the full details of one customer (including the age).

    Args:
        customer (sqlite3.Row): Customer row to show.
    """
    print_details([
        ("ID", customer["id"]),
        ("Name", customer["name"]),
        ("Tax ID", customer["tax_id"]),
        ("Email", customer["email"]),
        ("Phone", customer["phone"]),
        ("Birth date", f"{customer['birth_date']} ({calculate_age(customer['birth_date'])} years)"),
        ("Balance", money(customer["balance"])),
        ("Status", customer["status"]),
        ("Registered on", customer["created_at"]),
    ])


def print_customers(rows):
    """Print a list of customers as a table.

    Args:
        rows (list[sqlite3.Row]): Customer rows to show.
    """
    print_table(
        ["ID", "Name", "Tax ID", "Email", "Phone", "Balance", "Status"],
        [(c["id"], c["name"], c["tax_id"], c["email"], c["phone"],
          money(c["balance"]), c["status"]) for c in rows],
    )


def register_customer():
    """Register a new customer.

    Asks for the name, tax ID, email, phone and birth date. Duplicated tax
    IDs and emails are refused. New customers start with status
    ``active`` and balance 0.
    """
    print_header("REGISTER CUSTOMER")
    name = read_text("Full name")
    tax_id = read_tax_id()
    email = read_email("Email")
    # tax id and email must be unique
    if fetch_one("SELECT 1 FROM customers WHERE tax_id = ? OR email = ?", (tax_id, email)):
        print("  Error: there is already a customer with that tax ID or email.")
        return
    phone = read_text("Phone", required=False)
    birth_date = read_birth_date()

    # new customers start active with balance 0
    cursor = execute(
        """INSERT INTO customers (name, tax_id, email, phone, birth_date, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (name, tax_id, email, phone, birth_date, now()),
    )
    print(f"\n  Customer '{name}' registered with ID {cursor.lastrowid}.")


def list_customers():
    """List all the customers, ordered by name."""
    print_header("CUSTOMERS")
    print_customers(fetch_all("SELECT * FROM customers ORDER BY name"))


def view_customer():
    """Ask for a customer ID and show the details of that customer."""
    print_header("CUSTOMER DETAILS")
    customer = ask_customer()
    if customer:
        show_customer(customer)


def search_customers():
    """Search customers by part of the name, by ID or by tax ID."""
    print_header("SEARCH CUSTOMERS")
    # search by part of the name, id or tax id
    term = read_text("Name, ID or tax ID")
    rows = fetch_all(
        """SELECT * FROM customers
           WHERE name LIKE ? OR tax_id = ? OR CAST(id AS TEXT) = ?
           ORDER BY name""",
        (f"%{term}%", term, term),
    )
    print_customers(rows)


def edit_customer():
    """Edit the information of a customer.

    Pressing Enter keeps the current value. The tax ID and the email cannot
    belong to another customer.
    """
    print_header("EDIT CUSTOMER")
    customer = ask_customer()
    if customer is None:
        return
    print("  (press Enter to keep the current value)")
    name = read_text("Full name", default=customer["name"])
    tax_id = read_tax_id(default=customer["tax_id"])
    email = read_email("Email", default=customer["email"])
    # tax id and email can't belong to another customer
    if fetch_one("SELECT 1 FROM customers WHERE (tax_id = ? OR email = ?) AND id <> ?",
                 (tax_id, email, customer["id"])):
        print("  Error: that tax ID or email belongs to another customer.")
        return
    phone = read_text("Phone", default=customer["phone"] or "", required=False)
    birth_date = read_birth_date(default=customer["birth_date"])

    execute(
        "UPDATE customers SET name = ?, tax_id = ?, email = ?, phone = ?, birth_date = ? WHERE id = ?",
        (name, tax_id, email, phone, birth_date, customer["id"]),
    )
    print("\n  Customer updated successfully.")


def has_history(customer_id):
    """Check if a customer has any activity history.

    Args:
        customer_id (int): ID of the customer.

    Returns:
        bool: True if the customer has transactions or game sessions.
    """
    row = fetch_one(
        """SELECT (SELECT COUNT(*) FROM transactions WHERE customer_id = ?)
                + (SELECT COUNT(*) FROM session_players WHERE customer_id = ?)""",
        (customer_id, customer_id),
    )
    return row[0] > 0


def remove_customer():
    """Deactivate or delete a customer.

    Deactivating sets the status to ``inactive`` and keeps all the records.
    A customer can only be deleted permanently when there is no balance and
    no activity history, to keep the financial records correct.
    """
    print_header("DELETE / DEACTIVATE CUSTOMER")
    customer = ask_customer()
    if customer is None:
        return
    show_customer(customer)
    print()
    # deactivate keeps all the records
    action = read_option("Action", ["deactivate", "delete", "cancel"])

    if action == "deactivate":
        execute("UPDATE customers SET status = 'inactive' WHERE id = ?", (customer["id"],))
        print("\n  Customer deactivated.")
    elif action == "delete":
        # only customers without balance and history can be deleted
        if customer["balance"] > 0 or has_history(customer["id"]):
            print("\n  This customer has a balance or activity history and cannot be "
                  "deleted. Deactivate it instead.")
        elif confirm("Delete this customer permanently?"):
            execute("DELETE FROM customers WHERE id = ?", (customer["id"],))
            print("  Customer deleted.")
    else:
        print("  Operation cancelled.")


def change_status():
    """Change the status of a customer.

    The possible statuses are in ``STATUSES``. Only active customers can
    play and make transactions (checked by the games and finance modules).
    """
    print_header("CHANGE CUSTOMER STATUS")
    customer = ask_customer()
    if customer is None:
        return
    print(f"  {customer['name']} - current status: {customer['status']}")
    status = read_option("New status", STATUSES, default=customer["status"])
    execute("UPDATE customers SET status = ? WHERE id = ?", (status, customer["id"]))
    print(f"\n  Status of {customer['name']} changed to '{status}'.")


def list_by_status():
    """List the customers that have a given status."""
    print_header("CUSTOMERS BY STATUS")
    status = read_option("Status", STATUSES)
    print_customers(fetch_all("SELECT * FROM customers WHERE status = ? ORDER BY name", (status,)))


def financial_info():
    """Show the balance and the financial information of a player.

    Includes the total deposited and withdrawn, the chips bought and
    exchanged (cancelled transactions are ignored), the game sessions
    played, the total bet, the total won and the gaming result.
    """
    print_header("PLAYER FINANCIAL INFORMATION")
    customer = ask_customer()
    if customer is None:
        return
    # total of each transaction type (cancelled ones don't count)
    totals = {row["type"]: row["total"] for row in fetch_all(
        """SELECT type, SUM(amount) AS total FROM transactions
           WHERE customer_id = ? AND status = 'completed' GROUP BY type""",
        (customer["id"],),
    )}
    # totals of the game sessions
    games = fetch_one(
        """SELECT COUNT(*) AS sessions,
                  COALESCE(SUM(total_bet), 0) AS bet,
                  COALESCE(SUM(total_won), 0) AS won
           FROM session_players WHERE customer_id = ?""",
        (customer["id"],),
    )
    print_details([
        ("Customer", f"{customer['name']} (ID {customer['id']})"),
        ("Status", customer["status"]),
        ("Current balance", money(customer["balance"])),
        ("Total deposited", money(totals.get("deposit"))),
        ("Total withdrawn", money(totals.get("withdrawal"))),
        ("Chips bought", money(totals.get("chip_purchase"))),
        ("Chips exchanged", money(totals.get("chip_exchange"))),
        ("Game sessions played", games["sessions"]),
        ("Total bet", money(games["bet"])),
        ("Total won", money(games["won"])),
        ("Gaming result", money(games["won"] - games["bet"])),
    ])


def activity_history():
    """Show the activity history of a player, newest first.

    Transactions and game sessions are shown together in a single table.
    """
    print_header("PLAYER ACTIVITY HISTORY")
    customer = ask_customer()
    if customer is None:
        return
    rows = fetch_all(
        """SELECT t.created_at AS date, 'transaction' AS activity,
                  t.type || CASE WHEN t.status = 'cancelled' THEN ' (cancelled)' ELSE '' END AS details,
                  CASE WHEN t.type IN ('withdrawal', 'chip_purchase') THEN -t.amount
                       ELSE t.amount END AS amount
           FROM transactions t
           WHERE t.customer_id = ?
           UNION ALL
           SELECT s.start_time, 'game session',
                  g.name || ' at table ' || gt.number
                      || ' (bet ' || printf('%.2f', sp.total_bet)
                      || ', won ' || printf('%.2f', sp.total_won) || ')',
                  sp.total_won - sp.total_bet
           FROM session_players sp
           JOIN game_sessions s ON s.id = sp.session_id
           JOIN game_tables gt ON gt.id = s.table_id
           JOIN games g ON g.id = gt.game_id
           WHERE sp.customer_id = ?
           ORDER BY date DESC""",
        (customer["id"], customer["id"]),
    )
    print(f"  {customer['name']} (ID {customer['id']})\n")
    print_table(["Date", "Activity", "Details", "Amount / result"],
                [(r["date"], r["activity"], r["details"], money(r["amount"])) for r in rows])


def menu():
    """Show the customers menu and run the chosen option."""
    init_db()
    run_menu("CUSTOMER MANAGEMENT", [
        ("Register customer", register_customer),
        ("List customers", list_customers),
        ("List customers by status", list_by_status),
        ("Search customers", search_customers),
        ("View customer details", view_customer),
        ("Edit customer", edit_customer),
        ("Change customer status", change_status),
        ("Delete / deactivate customer", remove_customer),
        ("Balance and financial information", financial_info),
        ("Player activity history", activity_history),
    ], exit_label="Exit")


if __name__ == "__main__":
    menu()