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

# folder where the reports are saved
REPORTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports")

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


# default period: first day of the current month until today
def read_period():
    start = read_date("Start date", default=today()[:8] + "01")
    end = read_date("End date", default=today())
    if end < start:
        print("  The end date was before the start date, so the dates were swapped.")
        start, end = end, start
    return start, end


# all the figures of a period (used by the reports)
def period_figures(start, end):
    cash = {row["type"]: row["total"] for row in fetch_all(
        """SELECT type, SUM(amount) AS total FROM transactions
           WHERE status = 'completed' AND date(created_at) BETWEEN ? AND ?
           GROUP BY type""",
        (start, end),
    )}
    gaming = fetch_one(
        """SELECT COALESCE(SUM(sp.total_bet), 0) AS bets, COALESCE(SUM(sp.total_won), 0) AS paid
           FROM session_players sp JOIN game_sessions s ON s.id = sp.session_id
           WHERE date(s.start_time) BETWEEN ? AND ?""",
        (start, end),
    )
    expenses = fetch_all(
        """SELECT category, SUM(amount) AS total FROM expenses
           WHERE expense_date BETWEEN ? AND ?
           GROUP BY category ORDER BY total DESC""",
        (start, end),
    )
    # gaming revenue = bets - amount paid to players
    revenue = gaming["bets"] - gaming["paid"]
    total_expenses = sum(row["total"] for row in expenses)
    return {
        "start": start,
        "end": end,
        "deposits": cash.get("deposit", 0),
        "withdrawals": cash.get("withdrawal", 0),
        "chip_purchases": cash.get("chip_purchase", 0),
        "chip_exchanges": cash.get("chip_exchange", 0),
        "bets": gaming["bets"],
        "paid": gaming["paid"],
        "revenue": revenue,
        "expenses": expenses,
        "total_expenses": total_expenses,
        "net": revenue - total_expenses,
    }


def revenue_and_expenses():
    print_header("REVENUE AND EXPENSES")
    figures = period_figures(*read_period())
    print()
    print_details([
        ("Period", f"{figures['start']} to {figures['end']}"),
        ("Total bets", money(figures["bets"])),
        ("Paid to players", money(figures["paid"])),
        ("Gaming revenue", money(figures["revenue"])),
        ("Total expenses", money(figures["total_expenses"])),
        ("Net result", money(figures["net"])),
    ])
    if figures["expenses"]:
        print("\n  Expenses by category:")
        print_table(["Category", "Amount"],
                    [(row["category"], money(row["total"])) for row in figures["expenses"]])


# lines of the report (shown on screen and saved to the file)
def build_report(figures):
    def line(label, value):
        return f"  {label:<28}{money(value):>20}"

    lines = [
        "=" * 52,
        "  CASINO FINANCIAL REPORT",
        "=" * 52,
        f"  Period    : {figures['start']} to {figures['end']}",
        f"  Generated : {now()}",
        "",
        "  CASH MOVEMENTS",
        line("Deposits", figures["deposits"]),
        line("Withdrawals", figures["withdrawals"]),
        line("Chips bought", figures["chip_purchases"]),
        line("Chips exchanged", figures["chip_exchanges"]),
        "",
        "  GAMING",
        line("Total bets", figures["bets"]),
        line("Paid to players", figures["paid"]),
        line("Gaming revenue", figures["revenue"]),
        "",
        "  EXPENSES",
    ]
    if figures["expenses"]:
        lines += [line(row["category"].capitalize(), row["total"]) for row in figures["expenses"]]
    else:
        lines.append("  (no expenses in this period)")
    lines += [
        line("Total expenses", figures["total_expenses"]),
        "",
        "  " + "-" * 48,
        line("NET RESULT", figures["net"]),
        "=" * 52,
    ]
    return lines


def financial_report():
    print_header("FINANCIAL REPORT")
    start, end = read_period()
    lines = build_report(period_figures(start, end))
    print("\n" + "\n".join(lines))

    if confirm("\nSave the report to a text file?"):
        # the file is saved in the reports folder
        os.makedirs(REPORTS_DIR, exist_ok=True)
        filename = os.path.join(REPORTS_DIR, f"financial_report_{start}_to_{end}.txt")
        with open(filename, "w", encoding="utf-8") as file:
            file.write("\n".join(lines) + "\n")
        print(f"  Report saved to: {filename}")


def game_statistics():
    print_header("GAME STATISTICS")
    rows = fetch_all(
        """SELECT g.name,
                  COUNT(DISTINCT s.id) AS sessions,
                  COUNT(sp.id) AS players,
                  COALESCE(SUM(sp.total_bet), 0) AS bets,
                  COALESCE(SUM(sp.total_won), 0) AS paid
           FROM games g
           LEFT JOIN game_tables t ON t.game_id = g.id
           LEFT JOIN game_sessions s ON s.table_id = t.id
           LEFT JOIN session_players sp ON sp.session_id = s.id
           GROUP BY g.id"""
    )
    # most profitable games first
    stats = sorted(rows, key=lambda r: r["bets"] - r["paid"], reverse=True)
    print_table(
        ["Game", "Sessions", "Players", "Total bets", "Paid out", "House result", "Margin"],
        [(r["name"], r["sessions"], r["players"], money(r["bets"]), money(r["paid"]),
          money(r["bets"] - r["paid"]),
          f"{(r['bets'] - r['paid']) / r['bets'] * 100:.1f}%" if r["bets"] else "-")
         for r in stats],
    )
    if stats and stats[0]["bets"]:
        print(f"\n  Most profitable game: {stats[0]['name']}")


def casino_summary():
    print_header("CASINO FINANCIAL SUMMARY")
    customers = fetch_one(
        """SELECT COUNT(*) AS total, COALESCE(SUM(status = 'active'), 0) AS active,
                  COALESCE(SUM(balance), 0) AS balances
           FROM customers"""
    )
    employees = fetch_one(
        "SELECT COUNT(*) AS total, COALESCE(SUM(salary), 0) AS payroll FROM employees WHERE active = 1"
    )
    tables = fetch_one(
        "SELECT COUNT(*) AS total, COALESCE(SUM(status = 'occupied'), 0) AS occupied FROM game_tables"
    )
    open_sessions = fetch_one("SELECT COUNT(*) FROM game_sessions WHERE status = 'open'")[0]
    # all time
    figures = period_figures("0001-01-01", "9999-12-31")

    print_details([
        ("Customers (active / total)", f"{customers['active']} / {customers['total']}"),
        ("Money in customer accounts", money(customers["balances"])),
        ("Active employees", employees["total"]),
        ("Monthly payroll", money(employees["payroll"])),
        ("Tables (occupied / total)", f"{tables['occupied']} / {tables['total']}"),
        ("Open game sessions", open_sessions),
        ("Total deposits", money(figures["deposits"])),
        ("Total withdrawals", money(figures["withdrawals"])),
        ("Gaming revenue", money(figures["revenue"])),
        ("Total expenses", money(figures["total_expenses"])),
        ("Net result", money(figures["net"])),
    ])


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


def reports_menu():
    run_menu("REPORTS AND STATISTICS", [
        ("Revenue and expenses", revenue_and_expenses),
        ("Financial report", financial_report),
        ("Game statistics", game_statistics),
        ("Casino financial summary", casino_summary),
    ])


def menu():
    init_db()
    run_menu("FINANCE AND REPORTS", [
        ("Transactions", transactions_menu),
        ("Expenses", expenses_menu),
        ("Reports and statistics", reports_menu),
    ], exit_label="Exit")


if __name__ == "__main__":
    menu()
