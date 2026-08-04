"""Bootstrap CLI for control-plane staff accounts.

The staff realm has no self-registration either — the first Platform_Admin
is created from the server shell at deployment time:

    python -m control_plane.create_staff admin@makelaelite.com "Nome Completo" Platform_Admin

MFA setup is forced on the account's first session in the admin app.
"""

import getpass
import sys

import bcrypt

from database.connection import system_transaction

VALID_ROLES = ("Platform_Admin", "Sales", "Support")


def main():
    if len(sys.argv) != 4 or sys.argv[3] not in VALID_ROLES:
        print(f"Uso: python -m control_plane.create_staff <email> <nome> <{('|'.join(VALID_ROLES))}>")
        sys.exit(1)

    email, full_name, role = sys.argv[1].strip().lower(), sys.argv[2].strip(), sys.argv[3]
    password = getpass.getpass("Palavra-passe (mín. 12 caracteres): ")
    if len(password) < 12:
        print("Palavra-passe demasiado curta.")
        sys.exit(1)

    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    with system_transaction() as cur:
        cur.execute(
            """
            INSERT INTO staff_users (email, password_hash, full_name, role)
            VALUES (%s, %s, %s, %s) RETURNING staff_id
            """,
            (email, password_hash, full_name, role),
        )
        staff_id = cur.fetchone()["staff_id"]
    print(f"Conta de equipa criada: {email} ({role}) — id {staff_id}")
    print("MFA será configurado obrigatoriamente na primeira sessão.")


if __name__ == "__main__":
    main()
