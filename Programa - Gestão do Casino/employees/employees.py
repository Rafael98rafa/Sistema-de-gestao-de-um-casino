"""Employees and access control module of the Casino Management System.

Manages the casino employees (registration, listing, details, editing and
removal), the roles (admin, manager, employee, croupier and custom roles)
and the access permissions of each role. It also handles the login, with
passwords saved as PBKDF2-SHA256 hashes, and password changes.

On the first run the default permissions and a default administrator
(``admin`` / ``admin123``) are created. The data is stored in the
``employees``, ``roles`` and ``role_permissions`` tables (see
:mod:`core.db`).

Run it on its own with ``python employees/employees.py``.
"""

import hashlib
import hmac
import os
import sqlite3
import sys

# allow importing the core package from the program folder
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.db import DEFAULT_ROLES, execute, fetch_all, fetch_one, get_connection, init_db  # noqa: E402
from core.utils import (  # noqa: E402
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


def hash_password(password):
    """Create a secure hash of a password, to save in the database.

    A random salt is generated for each password and the hash is made with
    PBKDF2-SHA256. The password itself is never saved.

    Args:
        password (str): Password in plain text.

    Returns:
        str: The text ``salt$hash`` (both in hexadecimal).
    """
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, HASH_ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    """Check if a password matches a hash made by :func:`hash_password`.

    Args:
        password (str): Password typed by the user.
        stored_hash (str): The ``salt$hash`` saved in the database.

    Returns:
        bool: True if the password is correct.
    """
    salt_hex, digest_hex = stored_hash.split("$")
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), HASH_ITERATIONS)
    return hmac.compare_digest(digest.hex(), digest_hex)


def read_new_password():
    """Ask for a new password twice until both are equal and long enough.

    Returns:
        str: The new password, with at least ``MIN_PASSWORD_LENGTH``
        characters.
    """
    while True:
        password = read_password(f"Password (min. {MIN_PASSWORD_LENGTH} characters): ")
        if len(password) < MIN_PASSWORD_LENGTH:
            print(f"  The password must have at least {MIN_PASSWORD_LENGTH} characters.")
        elif password != read_password("Confirm password: "):
            print("  The passwords do not match.")
        else:
            return password


def get_roles():
    """Return all the roles.

    Returns:
        list[sqlite3.Row]: The roles, ordered by ID.
    """
    return fetch_all("SELECT * FROM roles ORDER BY id")


def choose_role(default=None):
    """Show the roles and ask the user to choose one.

    Args:
        default (str, optional): Name of the role chosen when the user just
            presses Enter.

    Returns:
        sqlite3.Row: The chosen role.
    """
    roles = get_roles()
    names = [role["name"] for role in roles]
    chosen = read_option("Role", names, default=default)
    return roles[names.index(chosen)]


def get_employee(employee_id):
    """Find an employee by ID, together with the name of their role.

    Args:
        employee_id (int): ID of the employee.

    Returns:
        sqlite3.Row or None: The employee row (with a ``role`` column), or
        None if it does not exist.
    """
    return fetch_one(EMPLOYEE_QUERY + " WHERE e.id = ?", (employee_id,))


def ask_employee():
    """Ask for an employee ID and return that employee.

    Prints a message when the employee does not exist.

    Returns:
        sqlite3.Row or None: The employee row, or None if it was not found.
    """
    employee = get_employee(read_int("Employee ID", min_value=1))
    if employee is None:
        print("  Employee not found.")
    return employee


def show_employee(employee):
    """Print the full details of one employee.

    Args:
        employee (sqlite3.Row): Employee row to show.
    """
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


def is_last_admin(employee):
    """Check if an employee is the only active administrator.

    Used to make sure the system never stays without an administrator.

    Args:
        employee (sqlite3.Row): Employee row (with a ``role`` column).

    Returns:
        bool: True if the employee is an active admin and there is no other.
    """
    if employee["role"] != "admin" or not employee["active"]:
        return False
    return fetch_one(ACTIVE_ADMINS_QUERY)[0] <= 1


def register_employee():
    """Register a new employee.

    Asks for the name, email, username, phone, role, salary, hire date and
    password. The email and the username must be unique.
    """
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
    """List all the employees, ordered by name."""
    print_header("EMPLOYEES")
    rows = fetch_all(EMPLOYEE_QUERY + " ORDER BY e.name")
    print_table(
        ["ID", "Name", "Role", "Email", "Phone", "Status"],
        [(e["id"], e["name"], e["role"], e["email"], e["phone"],
          "active" if e["active"] else "inactive") for e in rows],
    )


def view_employee():
    """Ask for an employee ID and show the details of that employee."""
    print_header("EMPLOYEE DETAILS")
    employee = ask_employee()
    if employee:
        show_employee(employee)


def edit_employee():
    """Edit the information of an employee.

    Pressing Enter keeps the current value. The email cannot belong to
    another employee and the last active administrator cannot be
    deactivated.
    """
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
    """Remove an employee after confirmation.

    Users cannot remove their own account, and the last active
    administrator cannot be removed.

    Args:
        user (sqlite3.Row): The logged employee.
    """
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
    """List all the roles and how many employees have each one."""
    print_header("ROLES")
    rows = fetch_all(
        """SELECT r.id, r.name, r.description, COUNT(e.id) AS total
           FROM roles r LEFT JOIN employees e ON e.role_id = r.id
           GROUP BY r.id ORDER BY r.id"""
    )
    print_table(["ID", "Role", "Description", "Employees"],
                [(r["id"], r["name"], r["description"], r["total"]) for r in rows])


def add_role():
    """Create a new role. Role names are unique and saved in lower case."""
    print_header("ADD ROLE")
    name = read_text("Role name").lower()
    if fetch_one("SELECT 1 FROM roles WHERE name = ?", (name,)):
        print("  Error: that role already exists.")
        return
    description = read_text("Description", required=False)
    execute("INSERT INTO roles (name, description) VALUES (?, ?)", (name, description))
    print(f"\n  Role '{name}' created.")


def edit_role():
    """Change the description of a role."""
    print_header("EDIT ROLE")
    role = choose_role()
    description = read_text("Description", default=role["description"] or "", required=False)
    execute("UPDATE roles SET description = ? WHERE id = ?", (description, role["id"]))
    print(f"\n  Role '{role['name']}' updated.")


def delete_role():
    """Delete a role after confirmation.

    The default roles (``PROTECTED_ROLES``) and roles that still have
    employees cannot be deleted.
    """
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
    """Change the role of an employee.

    The last active administrator must keep the admin role.
    """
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


def ensure_defaults():
    """Prepare the database for the first run.

    Creates the tables, adds the default permissions of each role (only if
    there are no permissions yet) and creates the default administrator
    account if there is no active administrator.
    """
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


def login():
    """Ask for the username and password of an employee.

    The user has ``MAX_LOGIN_ATTEMPTS`` attempts. Inactive accounts cannot
    log in.

    Returns:
        sqlite3.Row or None: The logged employee (with a ``role`` column),
        or None if the login failed.
    """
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
    """Change the password of the logged employee.

    The current password is asked first.

    Args:
        user (sqlite3.Row): The logged employee.
    """
    print_header("CHANGE MY PASSWORD")
    current = fetch_one("SELECT password_hash FROM employees WHERE id = ?", (user["id"],))
    if not verify_password(read_password("Current password: "), current["password_hash"]):
        print("  Wrong password.")
        return
    password = read_new_password()
    execute("UPDATE employees SET password_hash = ? WHERE id = ?", (hash_password(password), user["id"]))
    print("\n  Password changed successfully.")


def reset_password():
    """Set a new password for another employee (e.g. if they forgot it)."""
    print_header("RESET EMPLOYEE PASSWORD")
    employee = ask_employee()
    if employee is None:
        return
    print(f"  New password for {employee['name']} ({employee['username']})")
    password = read_new_password()
    execute("UPDATE employees SET password_hash = ? WHERE id = ?", (hash_password(password), employee["id"]))
    print("\n  Password reset successfully.")


def has_permission(user, permission):
    """Check if the role of an employee has a permission.

    The admin role always has every permission.

    Args:
        user (sqlite3.Row): The employee (with ``role`` and ``role_id``).
        permission (str): One of the keys of ``PERMISSIONS``.

    Returns:
        bool: True if the employee has the permission.
    """
    if user["role"] == "admin":
        return True
    return fetch_one(
        "SELECT 1 FROM role_permissions WHERE role_id = ? AND permission = ?",
        (user["role_id"], permission),
    ) is not None


def list_permissions():
    """Show a table with the permissions of every role and their meaning."""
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
    """Ask for a role and a permission (used to grant or revoke it).

    The admin role cannot be chosen because its permissions can't change.

    Returns:
        tuple: ``(role, permission)``, or ``(None, None)`` if the admin role
        was chosen.
    """
    role = choose_role()
    if role["name"] == "admin":
        print("  The admin role always has every permission and cannot be changed.")
        return None, None
    permission = read_option("Permission", list(PERMISSIONS))
    return role, permission


def grant_permission():
    """Give a permission to a role."""
    print_header("GRANT PERMISSION")
    role, permission = choose_role_and_permission()
    if role is None:
        return
    execute("INSERT OR IGNORE INTO role_permissions (role_id, permission) VALUES (?, ?)",
            (role["id"], permission))
    print(f"\n  Role '{role['name']}' now has the permission '{permission}'.")


def revoke_permission():
    """Take a permission away from a role."""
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
    """Show the menu of roles and permissions."""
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


def menu(user):
    """Show the employees menu.

    Only the options allowed by the permissions of the user are shown.

    Args:
        user (sqlite3.Row): The logged employee.
    """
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


def main():
    """Log in and show the employees menu (used when the module runs alone)."""
    user = login()
    if user:
        menu(user)


if __name__ == "__main__":
    main()
