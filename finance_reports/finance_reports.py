import os
import sys

# allow importing db.py and utils.py from the project root
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db import execute, fetch_all, fetch_one, get_connection, init_db  # noqa: E402
from utils import (  # noqa: E402
    confirm, money, now, print_details, print_header, print_table, read_date,
    read_float, read_int, read_option, read_text, run_menu, today,
)

# effect on the customer balance (+1 adds, -1 subtracts)
BALANCE_EFFECT = {
    "deposit": 1,
    "withdrawal": -1,
    "chip_purchase": -1,   # the customer uses balance to buy chips
    "chip_exchange": 1,    # the customer exchanges chips back into balance
}

EXPENSE_CATEGORIES = ["salaries", "maintenance", "utilities", "marketing", "supplies", "other"]

# transactions with the customer name
TRANSACTION_QUERY = """
    SELECT t.*, c.name AS customer
    FROM transactions t
    LEFT JOIN customers c ON c.id = t.customer_id
"""


# asks for an id and returns the customer (or None)
def ask_customer():
    customer = fetch_one("SELECT * FROM customers WHERE id = ?",
                         (read_int("Customer ID", min_value=1),))
    if customer is None:
        print("  Customer not found.")
    return customer


def print_transactions(rows):
    print_table(
        ["ID", "Date", "Customer", "Type", "Amount", "Status"],
        [(t["id"], t["created_at"], t["customer"], t["type"], money(t["amount"]), t["status"])
         for t in rows],
    )


# used by deposits, withdrawals and chip operations
def register_transaction(transaction_type):
    label = transaction_type.replace("_", " ")
    print_header(f"REGISTER {label.upper()}")
    customer = ask_customer()
    if customer is None:
        return
    print(f"  {customer['name']} | status: {customer['status']} | balance: {money(customer['balance'])}")
    # only active customers can make transactions
    if customer["status"] != "active":
        print("  Operation not allowed: only active customers can make transactions.")
        return

    amount = read_float("Amount (EUR)", min_value=0.01)
    # the balance can never be negative
    change = BALANCE_EFFECT[transaction_type] * amount
    if customer["balance"] + change < 0:
        print("  Operation not allowed: insufficient balance.")
        return
    description = read_text("Description", required=False)

    # save the transaction and the new balance together
    with get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO transactions (customer_id, type, amount, description, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (customer["id"], transaction_type, amount, description, now()),
        )
        conn.execute("UPDATE customers SET balance = ROUND(balance + ?, 2) WHERE id = ?",
                     (change, customer["id"]))
    print(f"\n  {label.capitalize()} registered (transaction {cursor.lastrowid}).")
    print(f"  New balance: {money(customer['balance'] + change)}")


def register_deposit():
    register_transaction("deposit")


def register_withdrawal():
    register_transaction("withdrawal")


def transaction_history():
    print_header("TRANSACTION HISTORY")
    customer_id = read_int("Customer ID (0 = all customers)", min_value=0, default=0)
    if customer_id:
        rows = fetch_all(TRANSACTION_QUERY + " WHERE t.customer_id = ? ORDER BY t.id DESC", (customer_id,))
    else:
        rows = fetch_all(TRANSACTION_QUERY + " ORDER BY t.id DESC")
    print()
    print_transactions(rows)


def buy_chips():
    register_transaction("chip_purchase")


def exchange_chips():
    register_transaction("chip_exchange")


# asks for an id, prints the transaction and returns it (or None)
def ask_transaction():
    transaction = fetch_one(TRANSACTION_QUERY + " WHERE t.id = ?",
                            (read_int("Transaction ID", min_value=1),))
    if transaction is None:
        print("  Transaction not found.")
        return None
    print_details([
        ("ID", transaction["id"]),
        ("Date", transaction["created_at"]),
        ("Customer", f"{transaction['customer']} (ID {transaction['customer_id']})"),
        ("Type", transaction["type"]),
        ("Amount", money(transaction["amount"])),
        ("Status", transaction["status"]),
        ("Description", transaction["description"]),
    ])
    return transaction


def view_transaction():
    print_header("TRANSACTION DETAILS")
    ask_transaction()


def cancel_transaction():
    print_header("CANCEL TRANSACTION")
    transaction = ask_transaction()
    if transaction is None:
        return
    if transaction["status"] == "cancelled":
        print("\n  This transaction is already cancelled.")
        return
    customer = fetch_one("SELECT * FROM customers WHERE id = ?", (transaction["customer_id"],))
    if customer is None:
        print("\n  The customer of this transaction no longer exists.")
        return
    # opposite effect of the original transaction
    change = -BALANCE_EFFECT[transaction["type"]] * transaction["amount"]
    if customer["balance"] + change < 0:
        print("\n  It cannot be cancelled: the customer balance would become negative.")
        return
    if not confirm("\nCancel this transaction?"):
        print("  Operation cancelled.")
        return

    with get_connection() as conn:
        conn.execute("UPDATE transactions SET status = 'cancelled' WHERE id = ?", (transaction["id"],))
        conn.execute("UPDATE customers SET balance = ROUND(balance + ?, 2) WHERE id = ?",
                     (change, customer["id"]))
    print(f"  Transaction cancelled. New balance of {customer['name']}: "
          f"{money(customer['balance'] + change)}")


def register_expense():
    print_header("REGISTER EXPENSE")
    category = read_option("Category", EXPENSE_CATEGORIES)
    amount = read_float("Amount (EUR)", min_value=0.01)
    description = read_text("Description", required=False)
    expense_date = read_date("Date", default=today())
    cursor = execute(
        "INSERT INTO expenses (category, amount, description, expense_date) VALUES (?, ?, ?, ?)",
        (category, amount, description, expense_date),
    )
    print(f"\n  Expense registered with ID {cursor.lastrowid}.")


def list_expenses():
    print_header("EXPENSES")
    rows = fetch_all("SELECT * FROM expenses ORDER BY expense_date DESC, id DESC")
    print_table(["ID", "Date", "Category", "Amount", "Description"],
                [(e["id"], e["expense_date"], e["category"], money(e["amount"]), e["description"])
                 for e in rows])
    if rows:
        print(f"\n  Total: {money(sum(e['amount'] for e in rows))}")


def delete_expense():
    print_header("DELETE EXPENSE")
    expense = fetch_one("SELECT * FROM expenses WHERE id = ?", (read_int("Expense ID", min_value=1),))
    if expense is None:
        print("  Expense not found.")
        return
    print(f"  {expense['expense_date']} | {expense['category']} | {money(expense['amount'])} | "
          f"{expense['description'] or '-'}")
    if confirm("Delete this expense?"):
        execute("DELETE FROM expenses WHERE id = ?", (expense["id"],))
        print("  Expense deleted.")
    else:
        print("  Operation cancelled.")


def transactions_menu():
    run_menu("TRANSACTIONS", [
        ("Register deposit", register_deposit),
        ("Register withdrawal", register_withdrawal),
        ("Buy chips", buy_chips),
        ("Exchange chips", exchange_chips),
        ("Transaction history", transaction_history),
        ("View transaction details", view_transaction),
        ("Cancel transaction", cancel_transaction),
    ])


def expenses_menu():
    run_menu("EXPENSES", [
        ("Register expense", register_expense),
        ("List expenses", list_expenses),
        ("Delete expense", delete_expense),
    ])


def menu():
    init_db()
    run_menu("FINANCE MANAGEMENT", [
        ("Transactions", transactions_menu),
        ("Expenses", expenses_menu),
    ], exit_label="Exit")


if __name__ == "__main__":
    menu()
