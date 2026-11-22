import hashlib
import hmac
import os
import sqlite3
import sys

# allow importing db.py and utils.py from the project root
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db import DEFAULT_ROLES, execute, fetch_all, fetch_one, get_connection, init_db  # noqa: E402
from utils import (  # noqa: E402
    confirm, money, print_details, print_header, print_table, read_date, read_email,
    read_float, read_int, read_option, read_password, read_text, run_menu, today,
)

HASH_ITERATIONS = 100_000
MIN_PASSWORD_LENGTH = 6
MAX_LOGIN_ATTEMPTS = 3
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "admin123"

# default roles can't be deleted
PROTECTED_ROLES = [name for name, _ in DEFAULT_ROLES]

# permissions that can be given to a role
PERMISSIONS = {
    "employees.view": "View employees and their details",
    "employees.manage": "Register, edit and remove employees",
    "roles.manage": "Manage roles, permissions and employee roles",
    "customers.manage": "Access the customers module",
    "games.manage": "Access the games and tables module",
    "finance.manage": "Access the finance and reports module",
}

# default permissions of each role (admin always has all of them)
DEFAULT_PERMISSIONS = {
    "manager": ["employees.view", "employees.manage", "customers.manage",
                "games.manage", "finance.manage"],
    "employee": ["customers.manage", "finance.manage"],
    "croupier": ["games.manage"],
}

# employees with the name of their role
EMPLOYEE_QUERY = """
    SELECT e.*, r.name AS role
    FROM employees e
    JOIN roles r ON r.id = e.role_id
"""

# counts the active admins
ACTIVE_ADMINS_QUERY = """
    SELECT COUNT(*)
    FROM employees e
    JOIN roles r ON r.id = e.role_id
    WHERE r.name = 'admin' AND e.active = 1
"""


# the password is saved as salt$hash (never in plain text)
def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, HASH_ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


# checks a password against the saved salt$hash
def verify_password(password, stored_hash):
    salt_hex, digest_hex = stored_hash.split("$")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), HASH_ITERATIONS)
    return hmac.compare_digest(digest.hex(), digest_hex)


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


# true if the employee is the only active admin
def is_last_admin(employee):
    if employee["role"] != "admin" or not employee["active"]:
        return False
    return fetch_one(ACTIVE_ADMINS_QUERY)[0] <= 1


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
    # the system can't stay without an admin
    if status == "inactive" and is_last_admin(employee):
        print("  Error: the last active administrator cannot be deactivated.")
        return

    execute(
        "UPDATE employees SET name = ?, email = ?, phone = ?, salary = ?, active = ? WHERE id = ?",
        (name, email, phone, salary, 1 if status == "active" else 0, employee["id"]),
    )
    print("\n  Employee updated successfully.")


def remove_employee(user):
    print_header("REMOVE EMPLOYEE")
    employee = ask_employee()
    if employee is None:
        return
    if employee["id"] == user["id"]:
        print("  Error: you cannot remove your own account.")
        return
    if is_last_admin(employee):
        print("  Error: the last active administrator cannot be removed.")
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
    if role["name"] != "admin" and is_last_admin(employee):
        print("  Error: the last active administrator must keep the admin role.")
        return
    execute("UPDATE employees SET role_id = ? WHERE id = ?", (role["id"], employee["id"]))
    print(f"\n  {employee['name']} is now '{role['name']}'.")


# first run: default permissions and default admin account
def ensure_defaults():
    init_db()
    with get_connection() as conn:
        # add the default permissions if there are none
        if conn.execute("SELECT COUNT(*) FROM role_permissions").fetchone()[0] == 0:
            for role_name, permissions in DEFAULT_PERMISSIONS.items():
                role = conn.execute("SELECT id FROM roles WHERE name = ?", (role_name,)).fetchone()
                conn.executemany(
                    "INSERT INTO role_permissions (role_id, permission) VALUES (?, ?)",
                    [(role["id"], permission) for permission in permissions],
                )

        # create the default admin if there is no active admin
        if conn.execute(ACTIVE_ADMINS_QUERY).fetchone()[0] == 0:
            admin_role = conn.execute("SELECT id FROM roles WHERE name = 'admin'").fetchone()
            try:
                conn.execute(
                    """INSERT INTO employees (name, email, role_id, username, password_hash, hire_date)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    ("Administrator", "admin@casino.com", admin_role["id"],
                     DEFAULT_ADMIN_USERNAME, hash_password(DEFAULT_ADMIN_PASSWORD), today()),
                )
                print(f"\n  Default administrator created -> username: {DEFAULT_ADMIN_USERNAME}"
                      f" | password: {DEFAULT_ADMIN_PASSWORD}")
                print("  Please change this password after logging in.")
            except sqlite3.IntegrityError:
                print("\n  Warning: there is no active administrator and the 'admin' "
                      "username is already in use.")


# returns the logged employee, or None after 3 failed attempts
def login():
    ensure_defaults()
    print_header("CASINO MANAGEMENT SYSTEM - LOGIN")
    for attempt in range(1, MAX_LOGIN_ATTEMPTS + 1):
        username = read_text("Username").lower()
        password = read_password("Password: ")
        employee = fetch_one(EMPLOYEE_QUERY + " WHERE e.username = ?", (username,))

        if employee and verify_password(password, employee["password_hash"]):
            if not employee["active"]:
                print("  This account is inactive. Contact an administrator.")
                return None
            print(f"\n  Welcome, {employee['name']}! (role: {employee['role']})")
            return employee
        print("  Invalid username or password.")
        if attempt < MAX_LOGIN_ATTEMPTS:
            print(f"  Attempts left: {MAX_LOGIN_ATTEMPTS - attempt}")

    print("\n  Too many failed attempts. Access denied.")
    return None


def change_password(user):
    print_header("CHANGE MY PASSWORD")
    current = fetch_one("SELECT password_hash FROM employees WHERE id = ?", (user["id"],))
    if not verify_password(read_password("Current password: "), current["password_hash"]):
        print("  Wrong password.")
        return
    password = read_new_password()
    execute("UPDATE employees SET password_hash = ? WHERE id = ?", (hash_password(password), user["id"]))
    print("\n  Password changed successfully.")


# new password for another employee (e.g. if they forgot it)
def reset_password():
    print_header("RESET EMPLOYEE PASSWORD")
    employee = ask_employee()
    if employee is None:
        return
    print(f"  New password for {employee['name']} ({employee['username']})")
    password = read_new_password()
    execute("UPDATE employees SET password_hash = ? WHERE id = ?", (hash_password(password), employee["id"]))
    print("\n  Password reset successfully.")


# the admin always has every permission
def has_permission(user, permission):
    if user["role"] == "admin":
        return True
    return fetch_one(
        "SELECT 1 FROM role_permissions WHERE role_id = ? AND permission = ?",
        (user["role_id"], permission),
    ) is not None


def list_permissions():
    print_header("ACCESS PERMISSIONS")
    roles = get_roles()
    # pairs (role_id, permission) saved in the database
    granted = {(row["role_id"], row["permission"])
               for row in fetch_all("SELECT role_id, permission FROM role_permissions")}
    rows = []
    for permission in PERMISSIONS:
        rows.append([permission] + [
            "yes" if role["name"] == "admin" or (role["id"], permission) in granted else "-"
            for role in roles
        ])
    print_table(["Permission"] + [role["name"] for role in roles], rows)

    print("\n  Description:")
    for permission, description in PERMISSIONS.items():
        print(f"    {permission.ljust(17)} {description}")


def choose_role_and_permission():
    role = choose_role()
    if role["name"] == "admin":
        print("  The admin role always has every permission and cannot be changed.")
        return None, None
    permission = read_option("Permission", list(PERMISSIONS))
    return role, permission


def grant_permission():
    print_header("GRANT PERMISSION")
    role, permission = choose_role_and_permission()
    if role is None:
        return
    execute("INSERT OR IGNORE INTO role_permissions (role_id, permission) VALUES (?, ?)",
            (role["id"], permission))
    print(f"\n  Role '{role['name']}' now has the permission '{permission}'.")


def revoke_permission():
    print_header("REVOKE PERMISSION")
    role, permission = choose_role_and_permission()
    if role is None:
        return
    cursor = execute("DELETE FROM role_permissions WHERE role_id = ? AND permission = ?",
                     (role["id"], permission))
    if cursor.rowcount:
        print(f"\n  Permission '{permission}' removed from role '{role['name']}'.")
    else:
        print(f"\n  Role '{role['name']}' did not have the permission '{permission}'.")


def roles_menu():
    run_menu("ROLES AND PERMISSIONS", [
        ("List roles", list_roles),
        ("Add role", add_role),
        ("Edit role", edit_role),
        ("Delete role", delete_role),
        ("Change employee role", change_employee_role),
        ("View permissions", list_permissions),
        ("Grant permission", grant_permission),
        ("Revoke permission", revoke_permission),
    ])


# only shows the options allowed for the user
def menu(user):
    options = []
    if has_permission(user, "employees.manage"):
        options.append(("Register employee", register_employee))
    if has_permission(user, "employees.view") or has_permission(user, "employees.manage"):
        options += [("List employees", list_employees),
                    ("View employee details", view_employee)]
    if has_permission(user, "employees.manage"):
        options += [("Edit employee", edit_employee),
                    ("Remove employee", lambda: remove_employee(user)),
                    ("Reset employee password", reset_password)]
    if has_permission(user, "roles.manage"):
        options.append(("Manage roles and permissions", roles_menu))
    options.append(("Change my password", lambda: change_password(user)))

    run_menu(f"EMPLOYEE MANAGEMENT - {user['name']} ({user['role']})", options)


# login first, then the menu
def main():
    user = login()
    if user:
        menu(user)


if __name__ == "__main__":
    main()
