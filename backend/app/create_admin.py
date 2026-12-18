
import getpass
import re
import sys

from app.auth import hash_password
from app.user_store import (
    create_user,
    get_user_by_email,
    init_user_db,
)


def validate_email(email: str) -> bool:
    """Basic email validation."""
    return bool(
        re.fullmatch(
            r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
            email.strip(),
        )
    )


def main():
    print("\n===================================")
    print("       CODEGUARD AI ADMIN SETUP")
    print("===================================\n")

    init_user_db()

    name = input("Enter admin name: ").strip()
    email = input("Enter admin email: ").strip().lower()

    if not name:
        print("Error: Admin name cannot be empty.")
        sys.exit(1)

    if not validate_email(email):
        print("Error: Enter a valid email address.")
        sys.exit(1)

    if get_user_by_email(email):
        print("Error: An account with this email already exists.")
        sys.exit(1)

    password = getpass.getpass("Enter admin password: ")
    confirm_password = getpass.getpass("Confirm admin password: ")

    if len(password) < 12:
        print("Error: Admin password must contain at least 12 characters.")
        sys.exit(1)

    if password != confirm_password:
        print("Error: Passwords do not match.")
        sys.exit(1)

    try:
        password_digest = hash_password(password)

        user_id = create_user(
            name=name,
            email=email,
            password_hash=password_digest,
            role="admin",
        )

        print("\nAdmin account created successfully!")
        print(f"Admin ID: {user_id}")
        print(f"Admin Email: {email}")
        print("Role: admin")

    except Exception as error:
        print(f"\nAdmin creation failed: {type(error).__name__}")
        sys.exit(1)


if __name__ == "__main__":
    main()
