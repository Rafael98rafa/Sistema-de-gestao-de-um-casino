# final version (commit03) of each module
from customers import commit03 as customers
from employees import commit03 as employees
from finance_reports import commit03 as finance
from games_tables import commit03 as games
from utils import run_menu


def main():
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
