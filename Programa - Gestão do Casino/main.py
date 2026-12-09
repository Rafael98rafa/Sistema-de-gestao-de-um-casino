"""Entry point of the Casino Management System.

Asks the employee to log in and then shows the main menu with only the
modules that the role of that employee is allowed to use.

Run it from this folder with ``python main.py`` (``py main.py`` on Windows).
"""

from customers import customers
from employees import employees
from finance_reports import finance_reports as finance
from games_tables import games_tables as games
from core.utils import run_menu


def main():
    """Log in and show the main menu of the system.

    The options of the menu depend on the permissions of the role of the
    logged employee (see :func:`employees.employees.has_permission`).
    Every user can change their own password. If the login fails the
    program ends.
    """
    user = employees.login()
    if user is None:
        return

    # only show the modules allowed for the role of the user
    options = []
    if any(employees.has_permission(user, p)
           for p in ("employees.view", "employees.manage", "roles.manage")):
        options.append(("Employees and access control", lambda: employees.menu(user)))
    if employees.has_permission(user, "customers.manage"):
        options.append(("Customers and players", customers.menu))
    if employees.has_permission(user, "games.manage"):
        options.append(("Games and tables", games.menu))
    if employees.has_permission(user, "finance.manage"):
        options.append(("Finance and reports", finance.menu))
    options.append(("Change my password", lambda: employees.change_password(user)))

    run_menu(f"CASINO MANAGEMENT SYSTEM - {user['name']} ({user['role']})",
             options, exit_label="Logout and exit")
    print("\n  Goodbye!")


if __name__ == "__main__":
    main()
