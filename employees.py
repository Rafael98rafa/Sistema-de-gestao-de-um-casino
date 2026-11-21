import hashlib
import os
import sys

# allow importing db.py and utils.py from the project root
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db import execute, fetch_all, fetch_one, init_db  # noqa: E402
from utils import (  # noqa: E402
    money, print_details, print_header, print_table, read_date, read_email,
    read_float, read_int, read_option, read_password, read_text, run_menu, today,
)

HASH_ITERATIONS = 100_000
MIN_PASSWORD_LENGTH = 6

# employees with the name of their role
EMPLOYEE_QUERY = """
    SELECT e.*, r.name AS role
    FROM employees e
    JOIN roles r ON r.id = e.role_id
"""


# the password is saved as salt$hash (never in plain text)
def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, HASH_ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


# asks for the password twice
def read_new_password():
    while True:
        password = read_password(f"Password (min. {MIN_PASSWORD_LENGTH} characters): ")
        if len(password) < MIN_PASSWORD_LENGTH:
            print(f"  The password must have at least {MIN_PASSWORD_LENGTH} characters.")
        elif password != read_password("Confirm password: "):
            print("  The passwords do not match.")
        else:
            return password


def get_roles():
    return fetch_all("SELECT * FROM roles ORDER BY id")


# shows the roles and returns the chosen one
def choose_role(default=None):
    roles = get_roles()
    names = [role["name"] for role in roles]
    chosen = read_option("Role", names, default=default)
    return roles[names.index(chosen)]


def get_employee(employee_id):
    return fetch_one(EMPLOYEE_QUERY + " WHERE e.id = ?", (employee_id,))


# asks for an id and returns the employee (or None)
def ask_employee():
    employee = get_employee(read_int("Employee ID", min_value=1))
    if employee is None:
        print("  Employee not found.")
    return employee


def show_employee(employee):
    print_details([
        ("ID", employee["id"]),
        ("Name", employee["name"]),
        ("Email", employee["email"]),
        ("Phone", employee["phone"]),
        ("Role", employee["role"]),
        ("Username", employee["username"]),
        ("Salary", money(employee["salary"])),
        ("Hire date", employee["hire_date"]),
        ("Status", "active" if employee["active"] else "inactive"),
    ])


def register_employee():
    print_header("REGISTER EMPLOYEE")
    name = read_text("Full name")
    email = read_email("Email")
    username = read_text("Username").lower()
    # email and username must be unique
    if fetch_one("SELECT 1 FROM employees WHERE email = ? OR username = ?", (email, username)):
        print("  Error: there is already an employee with that email or username.")
        return
    phone = read_text("Phone", required=False)
    role = choose_role()
    salary = read_float("Monthly salary (EUR)", min_value=0)
    hire_date = read_date("Hire date", default=today())
    password = read_new_password()

    cursor = execute(
        """INSERT INTO employees
           (name, email, phone, role_id, username, password_hash, salary, hire_date)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (name, email, phone, role["id"], username, hash_password(password), salary, hire_date),
    )
    print(f"\n  Employee '{name}' registered with ID {cursor.lastrowid}.")


def list_employees():
    print_header("EMPLOYEES")
    rows = fetch_all(EMPLOYEE_QUERY + " ORDER BY e.name")
    print_table(
        ["ID", "Name", "Role", "Email", "Phone", "Status"],
        [(e["id"], e["name"], e["role"], e["email"], e["phone"],
          "active" if e["active"] else "inactive") for e in rows],
    )


def view_employee():
    print_header("EMPLOYEE DETAILS")
    employee = ask_employee()
    if employee:
        show_employee(employee)


def menu():
    init_db()
    run_menu("EMPLOYEE MANAGEMENT", [
        ("Register employee", register_employee),
        ("List employees", list_employees),
        ("View employee details", view_employee),
    ], exit_label="Exit")


if __name__ == "__main__":
    menu()
