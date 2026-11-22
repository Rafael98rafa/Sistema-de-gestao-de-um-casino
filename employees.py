import hashlib
import os
import sys

# allow importing db.py and utils.py from the project root
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db import DEFAULT_ROLES, execute, fetch_all, fetch_one, init_db  # noqa: E402
from utils import (  # noqa: E402
    confirm, money, print_details, print_header, print_table, read_date, read_email,
    read_float, read_int, read_option, read_password, read_text, run_menu, today,
)

HASH_ITERATIONS = 100_000
MIN_PASSWORD_LENGTH = 6

# default roles can't be deleted
PROTECTED_ROLES = [name for name, _ in DEFAULT_ROLES]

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


def edit_employee():
    print_header("EDIT EMPLOYEE")
    employee = ask_employee()
    if employee is None:
        return
    print("  (press Enter to keep the current value)")
    name = read_text("Full name", default=employee["name"])
    email = read_email("Email", default=employee["email"])
    # the email can't belong to another employee
    if fetch_one("SELECT 1 FROM employees WHERE email = ? AND id <> ?", (email, employee["id"])):
        print("  Error: that email is already used by another employee.")
        return
    phone = read_text("Phone", default=employee["phone"] or "", required=False)
    salary = read_float("Monthly salary (EUR)", min_value=0, default=employee["salary"])
    status = read_option("Status", ["active", "inactive"],
                         default="active" if employee["active"] else "inactive")

    execute(
        "UPDATE employees SET name = ?, email = ?, phone = ?, salary = ?, active = ? WHERE id = ?",
        (name, email, phone, salary, 1 if status == "active" else 0, employee["id"]),
    )
    print("\n  Employee updated successfully.")


def remove_employee():
    print_header("REMOVE EMPLOYEE")
    employee = ask_employee()
    if employee is None:
        return
    show_employee(employee)
    if confirm("\nDo you really want to remove this employee?"):
        execute("DELETE FROM employees WHERE id = ?", (employee["id"],))
        print("  Employee removed.")
    else:
        print("  Operation cancelled.")


def list_roles():
    print_header("ROLES")
    rows = fetch_all(
        """SELECT r.id, r.name, r.description, COUNT(e.id) AS total
           FROM roles r LEFT JOIN employees e ON e.role_id = r.id
           GROUP BY r.id ORDER BY r.id"""
    )
    print_table(["ID", "Role", "Description", "Employees"],
                [(r["id"], r["name"], r["description"], r["total"]) for r in rows])


def add_role():
    print_header("ADD ROLE")
    name = read_text("Role name").lower()
    if fetch_one("SELECT 1 FROM roles WHERE name = ?", (name,)):
        print("  Error: that role already exists.")
        return
    description = read_text("Description", required=False)
    execute("INSERT INTO roles (name, description) VALUES (?, ?)", (name, description))
    print(f"\n  Role '{name}' created.")


def edit_role():
    print_header("EDIT ROLE")
    role = choose_role()
    description = read_text("Description", default=role["description"] or "", required=False)
    execute("UPDATE roles SET description = ? WHERE id = ?", (description, role["id"]))
    print(f"\n  Role '{role['name']}' updated.")


def delete_role():
    print_header("DELETE ROLE")
    role = choose_role()
    if role["name"] in PROTECTED_ROLES:
        print("  The default roles cannot be deleted.")
        return
    # roles in use can't be deleted
    total = fetch_one("SELECT COUNT(*) FROM employees WHERE role_id = ?", (role["id"],))[0]
    if total:
        print(f"  The role cannot be deleted: {total} employee(s) still have it.")
    elif confirm(f"Delete the role '{role['name']}'?"):
        execute("DELETE FROM roles WHERE id = ?", (role["id"],))
        print("  Role deleted.")


def change_employee_role():
    print_header("CHANGE EMPLOYEE ROLE")
    employee = ask_employee()
    if employee is None:
        return
    print(f"  {employee['name']} - current role: {employee['role']}")
    role = choose_role(default=employee["role"])
    execute("UPDATE employees SET role_id = ? WHERE id = ?", (role["id"], employee["id"]))
    print(f"\n  {employee['name']} is now '{role['name']}'.")


def roles_menu():
    run_menu("ROLES", [
        ("List roles", list_roles),
        ("Add role", add_role),
        ("Edit role", edit_role),
        ("Delete role", delete_role),
        ("Change employee role", change_employee_role),
    ])


def menu():
    init_db()
    run_menu("EMPLOYEE MANAGEMENT", [
        ("Register employee", register_employee),
        ("List employees", list_employees),
        ("View employee details", view_employee),
        ("Edit employee", edit_employee),
        ("Remove employee", remove_employee),
        ("Manage roles", roles_menu),
    ], exit_label="Exit")


if __name__ == "__main__":
    menu()
