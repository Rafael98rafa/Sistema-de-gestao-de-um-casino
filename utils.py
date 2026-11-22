import re
import sys
from datetime import date, datetime
from getpass import getpass

DATE_FORMAT = "%Y-%m-%d"
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
# simple email check (name@domain.com)
EMAIL_PATTERN = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")


# prints a title between two lines
def print_header(title):
    line = "=" * max(50, len(title) + 4)
    print(f"\n{line}\n  {title}\n{line}")


# prints a list of rows as an aligned table
def print_table(headers, rows):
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


# prints (label, value) pairs, one per line
def print_details(pairs):
    width = max(len(label) for label, _ in pairs)
    for label, value in pairs:
        print(f"  {label.ljust(width)} : {'-' if value in (None, '') else value}")


# 1234.5 -> 1,234.50 EUR
def money(value):
    return f"{value or 0:,.2f} EUR"


# the default is returned when the user just presses enter
def read_text(prompt, default=None, required=True):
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


# shared code of read_int and read_float
def _read_number(prompt, cast, min_value, max_value, default):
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
    return _read_number(prompt, int, min_value, max_value, default)


def read_float(prompt, min_value=None, max_value=None, default=None):
    return round(_read_number(prompt, float, min_value, max_value, default), 2)


def read_email(prompt, default=None):
    while True:
        value = read_text(prompt, default=default).lower()
        if EMAIL_PATTERN.match(value):
            return value
        print("  Invalid email (example: name@domain.com).")


def read_date(prompt, default=None):
    while True:
        value = read_text(f"{prompt} (YYYY-MM-DD)", default=default)
        try:
            datetime.strptime(value, DATE_FORMAT)
            return value
        except ValueError:
            print("  Invalid date. Use the format YYYY-MM-DD.")


# the user can type the number or the option itself
def read_option(prompt, options, default=None):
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


# hides the password when running in a real terminal
def read_password(prompt="Password: "):
    if sys.stdin.isatty():
        return getpass(prompt)
    return input(prompt)


def confirm(prompt):
    return input(f"{prompt} (y/n): ").strip().lower() in ("y", "yes")


# shows a numbered menu until the user chooses 0
def run_menu(title, options, exit_label="Back"):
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
    return date.today().strftime(DATE_FORMAT)


def now():
    return datetime.now().strftime(DATETIME_FORMAT)
