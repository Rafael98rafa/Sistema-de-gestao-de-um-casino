import os
import sys
from datetime import date, datetime

# allow importing db.py and utils.py from the project root
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db import execute, fetch_all, fetch_one, init_db  # noqa: E402
from utils import (  # noqa: E402
    DATE_FORMAT, money, now, print_details, print_header, print_table,
    read_date, read_email, read_int, read_text, run_menu,
)

MIN_AGE = 18


# age in years from a YYYY-MM-DD date
def calculate_age(birth_date):
    born = datetime.strptime(birth_date, DATE_FORMAT).date()
    current = date.today()
    # minus 1 if the birthday hasn't happened yet this year
    return current.year - born.year - ((current.month, current.day) < (born.month, born.day))


# the tax id (NIF) must have 9 digits
def read_tax_id(default=None):
    while True:
        tax_id = read_text("Tax ID (NIF, 9 digits)", default=default)
        if tax_id.isdigit() and len(tax_id) == 9:
            return tax_id
        print("  The tax ID must have exactly 9 digits.")


# customers must be adults
def read_birth_date(default=None):
    while True:
        birth_date = read_date("Birth date", default=default)
        age = calculate_age(birth_date)
        if MIN_AGE <= age <= 120:
            return birth_date
        print(f"  Invalid birth date: customers must be at least {MIN_AGE} years old.")


def get_customer(customer_id):
    return fetch_one("SELECT * FROM customers WHERE id = ?", (customer_id,))


# asks for an id and returns the customer (or None)
def ask_customer():
    customer = get_customer(read_int("Customer ID", min_value=1))
    if customer is None:
        print("  Customer not found.")
    return customer


def show_customer(customer):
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
    print_table(
        ["ID", "Name", "Tax ID", "Email", "Phone", "Balance", "Status"],
        [(c["id"], c["name"], c["tax_id"], c["email"], c["phone"],
          money(c["balance"]), c["status"]) for c in rows],
    )


def register_customer():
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
    print_header("CUSTOMERS")
    print_customers(fetch_all("SELECT * FROM customers ORDER BY name"))


def view_customer():
    print_header("CUSTOMER DETAILS")
    customer = ask_customer()
    if customer:
        show_customer(customer)


def menu():
    init_db()
    run_menu("CUSTOMER MANAGEMENT", [
        ("Register customer", register_customer),
        ("List customers", list_customers),
        ("View customer details", view_customer),
    ], exit_label="Exit")


if __name__ == "__main__":
    menu()