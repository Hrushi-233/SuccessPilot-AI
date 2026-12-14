import argparse
from getpass import getpass
import bcrypt
from backend.app.db import Session, User


def create(name, role, password):
    raw = password.encode()
    if not 12 <= len(raw) <= 72:
        raise ValueError("Use a password of 12 to 72 UTF-8 bytes")
    with Session.begin() as db:
        db.add(
            User(
                name=name,
                password=bcrypt.hashpw(raw, bcrypt.gensalt()).decode(),
                role=role,
            )
        )


def prompt_and_create(name, role):
    print("Choose a password of 12 to 72 UTF-8 bytes. Typing is hidden.")
    while True:
        password = getpass("New account password: ")
        try:
            create(name, role, password)
        except ValueError as exc:
            print(exc)
            continue
        print(f"Account '{name}' created.")
        return


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--role", choices=["manager", "viewer"], default="manager")
    args = parser.parse_args()
    prompt_and_create(args.name, args.role)
