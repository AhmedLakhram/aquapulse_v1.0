"""Outil en ligne de commande.

    python -m app.manage set-password admin@aquapulse.tn

Change le mot de passe d'un compte existant (mot de passe demandé sans écho).
"""
import getpass
import sys

from . import db
from .schemas import _check_password
from .security import hash_password


def set_password(email: str) -> int:
    email = email.strip().lower()
    with db.conn() as c:
        if not c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            print(f"Aucun compte pour {email}")
            return 1
        pwd = getpass.getpass("Nouveau mot de passe : ")
        if pwd != getpass.getpass("Confirmer : "):
            print("Les deux saisies diffèrent.")
            return 1
        try:
            _check_password(pwd)
        except ValueError as e:
            print(e)
            return 1
        h, s = hash_password(pwd)
        c.execute("UPDATE users SET pw_hash=?, salt=? WHERE email=?", (h, s, email))
    print("Mot de passe mis à jour.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "set-password":
        sys.exit(set_password(sys.argv[2]))
    print(__doc__)
    sys.exit(2)
