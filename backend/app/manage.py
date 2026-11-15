"""Outil en ligne de commande.

    python -m app.manage set-password admin@aquapulse.tn
    python -m app.manage disable-mfa admin@aquapulse.tn

set-password : change le mot de passe d'un compte existant (demandé sans écho) et ferme ses sessions.
disable-mfa  : retire la double authentification (administrateur qui a perdu son téléphone).
"""
import getpass
import sys

from . import auth_tokens, db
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
        uid = c.execute("SELECT id FROM users WHERE email=?", (email,)).scalar()
        auth_tokens.revoke_all(c, uid)
        db.audit(c, "manage.py", "password.set", str(uid), email)
    print("Mot de passe mis à jour.")
    return 0


def disable_mfa(email: str) -> int:
    email = email.strip().lower()
    with db.conn() as c:
        uid = c.execute("SELECT id FROM users WHERE email=?", (email,)).scalar()
        if uid is None:
            print(f"Aucun compte pour {email}")
            return 1
        c.execute("UPDATE users SET mfa_enabled=0, mfa_secret=NULL WHERE id=?", (uid,))
        auth_tokens.revoke_all(c, uid)
        db.audit(c, "manage.py", "mfa.reset", str(uid), email)
    print("Double authentification retirée. Elle pourra être réactivée depuis l'espace du compte.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "set-password":
        sys.exit(set_password(sys.argv[2]))
    if len(sys.argv) == 3 and sys.argv[1] == "disable-mfa":
        sys.exit(disable_mfa(sys.argv[2]))
    print(__doc__)
    sys.exit(2)
