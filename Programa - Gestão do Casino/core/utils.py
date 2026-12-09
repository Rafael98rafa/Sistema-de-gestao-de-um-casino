"""Console helpers of the Casino Management System.

Functions shared by every module to print headers, tables and details,
format money, read and validate user input (text, numbers, emails, dates,
options and passwords), show menus and get the current date and time.
"""

import re
import sys
from datetime import date, datetime
from getpass import getpass

DATE_FORMAT = "%Y-%m-%d"
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
# simple email check (name@domain.com)
EMAIL_PATTERN = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")


def print_header(title):
    """Print a title between two lines of ``=``.

    Args:
        title (str): Text of the title.
    """
    line = "=" * max(50, len(title) + 4)
    print(f"\n{line}\n  {title}\n{line}")


def print_table(headers, rows):
    """Print a list of rows as a table with aligned columns.

    ``None`` values are shown as ``-``. If there are no rows a message is
    printed instead of the table.

    Args:
        headers (list[str]): Titles of the columns.
        rows (list[sequence]): Rows to show, one value per column.
    """
    if not rows:
        print("  No records found.")
        return
    data = [["-" if value is None else str(value) for value in row] for row in rows]
    # width of each column = longest value
    widths = [max(len(str(header)), *(len(row[i]) for row in data))
              for i, header in enumerate(headers)]
    print("  " + " | ".join(str(h).ljust(w) for h, w in zip(headers, widths)))
    print("  " + "-+-".join("-" * w for w in widths))
    for row in data:
        print("  " + " | ".join(value.ljust(w) for value, w in zip(row, widths)))


def print_details(pairs):
    """Print ``(label, value)`` pairs, one per line, with aligned labels.

    Empty values (``None`` or ``""``) are shown as ``-``.

    Args:
        pairs (list[tuple[str, object]]): Labels and their values.
    """
    width = max(len(label) for label, _ in pairs)
    for label, value in pairs:
        print(f"  {label.ljust(width)} : {'-' if value in (None, '') else value}")


def money(value):
    """Format an amount of money in euros.

    Example: ``money(1234.5)`` returns ``"1,234.50 EUR"``.

    Args:
        value (float or None): Amount to format (``None`` counts as 0).

    Returns:
        str: The formatted amount.
    """
    return f"{value or 0:,.2f} EUR"


def read_text(prompt, default=None, required=True):
    """Ask the user for a line of text.

    Args:
        prompt (str): Text shown to the user.
        default (str, optional): Value returned when the user just presses
            Enter. It is shown between brackets.
        required (bool, optional): If True, an empty answer is refused
            (unless there is a default).

    Returns:
        str: The text typed (without spaces at the ends), the default, or
        ``""`` when the field is not required.
    """
    suffix = f" [{default}]" if default not in (None, "") else ""
    while True:
        value = input(f"{prompt}{suffix}: ").strip()
        if value:
            return value
        if default is not None:
            return default
        if not required:
            return ""
        print("  This field is required.")


def _read_number(prompt, cast, min_value, max_value, default):
    """Ask for a number until a valid one inside the limits is typed.

    Shared code of :func:`read_int` and :func:`read_float`. A comma is
    accepted as decimal separator.

    Args:
        prompt (str): Text shown to the user.
        cast (type): ``int`` or ``float``, used to convert the text.
        min_value (number or None): Smallest value accepted.
        max_value (number or None): Largest value accepted.
        default (number or None): Value returned when the user just presses
            Enter.

    Returns:
        int or float: The number typed or the default.
    """
    suffix = f" [{default}]" if default is not None else ""
    while True:
        value = input(f"{prompt}{suffix}: ").strip().replace(",", ".")
        if not value and default is not None:
            return default
        try:
            number = cast(value)
        except ValueError:
            print("  Please enter a valid number.")
            continue
        if min_value is not None and number < min_value:
            print(f"  The value must be at least {min_value}.")
        elif max_value is not None and number > max_value:
            print(f"  The value must be at most {max_value}.")
        else:
            return number


def read_int(prompt, min_value=None, max_value=None, default=None):
    """Ask the user for a whole number.

    Args:
        prompt (str): Text shown to the user.
        min_value (int, optional): Smallest value accepted.
        max_value (int, optional): Largest value accepted.
        default (int, optional): Value returned when the user just presses
            Enter.

    Returns:
        int: The number typed or the default.
    """
    return _read_number(prompt, int, min_value, max_value, default)


def read_float(prompt, min_value=None, max_value=None, default=None):
    """Ask the user for a decimal number (e.g. an amount of money).

    Args:
        prompt (str): Text shown to the user.
        min_value (float, optional): Smallest value accepted.
        max_value (float, optional): Largest value accepted.
        default (float, optional): Value returned when the user just
            presses Enter.

    Returns:
        float: The number typed (rounded to 2 decimal places) or the default.
    """
    return round(_read_number(prompt, float, min_value, max_value, default), 2)


def read_email(prompt, default=None):
    """Ask for an email address until a valid one is typed.

    Args:
        prompt (str): Text shown to the user.
        default (str, optional): Value returned when the user just presses
            Enter.

    Returns:
        str: The email address in lower case.
    """
    while True:
        value = read_text(prompt, default=default).lower()
        if EMAIL_PATTERN.match(value):
            return value
        print("  Invalid email (example: name@domain.com).")


def read_date(prompt, default=None):
    """Ask for a date until a valid one in the ``YYYY-MM-DD`` format is typed.

    Args:
        prompt (str): Text shown to the user (the format is added to it).
        default (str, optional): Value returned when the user just presses
            Enter.

    Returns:
        str: The date in the ``YYYY-MM-DD`` format.
    """
    while True:
        value = read_text(f"{prompt} (YYYY-MM-DD)", default=default)
        try:
            datetime.strptime(value, DATE_FORMAT)
            return value
        except ValueError:
            print("  Invalid date. Use the format YYYY-MM-DD.")


def read_option(prompt, options, default=None):
    """Show a numbered list of options and ask the user to choose one.

    The user can type the number of the option or the option itself
    (upper/lower case is ignored).

    Args:
        prompt (str): Text shown to the user.
        options (list): Options to choose from.
        default (optional): Option returned when the user just presses
            Enter.

    Returns:
        The chosen option (one of the items of ``options``).
    """
    for number, option in enumerate(options, start=1):
        print(f"  {number}. {option}")
    while True:
        value = read_text(prompt, default=default)
        if value.isdigit() and 1 <= int(value) <= len(options):
            return options[int(value) - 1]
        for option in options:
            if value.lower() == str(option).lower():
                return option
        print("  Invalid option.")


def read_password(prompt="Password: "):
    """Ask for a password.

    The typed characters are hidden when the program runs in a real
    terminal; otherwise (e.g. in some IDE consoles) a normal input is used.

    Args:
        prompt (str, optional): Text shown to the user.

    Returns:
        str: The password typed.
    """
    if sys.stdin.isatty():
        return getpass(prompt)
    return input(prompt)


def confirm(prompt):
    """Ask a yes/no question.

    Args:
        prompt (str): The question (`` (y/n)`` is added to it).

    Returns:
        bool: True if the user answered ``y`` or ``yes``.
    """
    return input(f"{prompt} (y/n): ").strip().lower() in ("y", "yes")


def run_menu(title, options, exit_label="Back"):
    """Show a numbered menu and run the chosen options until the user exits.

    Option ``0`` always leaves the menu.

    Args:
        title (str): Title of the menu.
        options (list[tuple[str, callable]]): Label of each option and the
            function (without arguments) that runs when it is chosen.
        exit_label (str, optional): Label of option ``0``.
    """
    while True:
        print_header(title)
        for number, (label, _) in enumerate(options, start=1):
            print(f"  {number}. {label}")
        print(f"  0. {exit_label}")
        choice = input("Choose an option: ").strip()
        if choice == "0":
            return
        if choice.isdigit() and 1 <= int(choice) <= len(options):
            options[int(choice) - 1][1]()
        else:
            print("  Invalid option.")


def today():
    """Return the current date.

    Returns:
        str: Today's date in the ``YYYY-MM-DD`` format.
    """
    return date.today().strftime(DATE_FORMAT)


def now():
    """Return the current date and time.

    Returns:
        str: The date and time in the ``YYYY-MM-DD HH:MM:SS`` format.
    """
    return datetime.now().strftime(DATETIME_FORMAT)
