"""Copie une base SQLite AquaPulse (v0.3) vers une base PostgreSQL neuve.

    cd backend
    python -m app.sqlite_to_postgres --target "postgresql+psycopg://…/aquapulse" --dry-run
    python -m app.sqlite_to_postgres --target "postgresql+psycopg://…/aquapulse" [--skip-demo]

Garanties :
- la base source est ouverte en LECTURE SEULE (`mode=ro`) : elle n'est jamais modifiée ;
- la base cible doit être neuve (aucune table AquaPulse, aucune version Alembic) : rien n'est écrasé ;
- tout se fait dans UNE transaction : schéma (Alembic 0001), copie, vérification, mise à jour vers la
  dernière révision. Si un compte de lignes ou un identifiant diffère, tout est annulé ;
- `--dry-run` fait tout le travail puis annule : rien n'est écrit dans la cible ;
- `--skip-demo` laisse de côté les données de démonstration de la v0.3 (incidents et coupures du jeu
  `_SEED`, comptes `@demo.tn`) et ce qui en dépend.
L'URL cible peut aussi venir de AQUAPULSE_DATABASE_URL. Le mot de passe n'est jamais affiché.
"""
import argparse
import os
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import create_engine, inspect, make_url, select, func, text

from . import db, migrations, models

DEFAULT_SOURCE = Path(__file__).resolve().parent.parent / "aquapulse_v2.db"
DEMO_EMAILS = {"citoyen@demo.tn", "agent.steg@demo.tn", "agent.sonede@demo.tn"}


class MigrationError(RuntimeError):
    pass


@dataclass
class Report:
    source_counts: dict = field(default_factory=dict)
    skipped: dict = field(default_factory=dict)
    expected: dict = field(default_factory=dict)
    target_counts: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    committed: bool = False

    def table(self) -> str:
        lines = [f"{'table':<14}{'source':>8}{'ignorées':>10}{'attendues':>11}{'cible':>8}  état"]
        for t in models.TABLE_ORDER:
            ok = self.expected.get(t) == self.target_counts.get(t)
            lines.append(f"{t:<14}{self.source_counts.get(t, 0):>8}{self.skipped.get(t, 0):>10}"
                         f"{self.expected.get(t, 0):>11}{self.target_counts.get(t, '—'):>8}  {'OK' if ok else 'ÉCART'}")
        return "\n".join(lines)


def open_source_readonly(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise MigrationError(f"Base source introuvable : {path}")
    c = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for t, cols in models.LEGACY_COLUMNS.items():
        if t not in tables:
            raise MigrationError(f"La source n'a pas de table « {t} » : ce n'est pas une base AquaPulse v0.3.")
        actual = [r[1] for r in c.execute(f"PRAGMA table_info({t})")]
        if set(actual) != set(cols):
            raise MigrationError(f"Table « {t} » de la source : colonnes inattendues ({', '.join(actual)}).")
    return c


def _demo_filters(rows: dict, report: Report) -> dict:
    """Identifiants à ignorer pour --skip-demo."""
    seed_inc = {(r[0], r[1], r[2], r[3], r[4], r[11]) for r in db._SEED}
    seed_sched = {(r[0], r[1], r[2], r[7]) for r in db._SEED_SCHEDULED}
    skip_inc = {r["id"] for r in rows["incidents"]
                if (r["net"], r["kind"], r["src"], r["gov"], r["place"], r["description"]) in seed_inc}
    skip_users = {r["id"] for r in rows["users"] if r["email"] in DEMO_EMAILS}
    skip_sched = {r["id"] for r in rows["scheduled"] if (r["net"], r["gov"], r["place"], r["why"]) in seed_sched}
    real_reporters_on_demo = [r for r in rows["reporters"]
                              if r["incident_id"] in skip_inc and r["user_id"] not in skip_users]
    if real_reporters_on_demo:
        report.warnings.append(
            f"{len(real_reporters_on_demo)} signalement(s) de vrais comptes étaient regroupés sur des incidents "
            "de démonstration : ils sont ignorés avec ces incidents.")
    return {"incidents": skip_inc, "users": skip_users, "scheduled": skip_sched}


def _select_rows(rows: dict, skip: dict | None) -> dict:
    if not skip:
        return rows
    keep = {
        "users": [r for r in rows["users"] if r["id"] not in skip["users"]],
        "incidents": [r for r in rows["incidents"] if r["id"] not in skip["incidents"]],
        "reporters": [r for r in rows["reporters"]
                      if r["incident_id"] not in skip["incidents"] and r["user_id"] not in skip["users"]],
        "notifications": [r for r in rows["notifications"]
                          if r["user_id"] not in skip["users"] and r["incident_id"] not in skip["incidents"]],
        "scheduled": [r for r in rows["scheduled"] if r["id"] not in skip["scheduled"]],
        "audit": rows["audit"],
    }
    return keep


def _key(table: str, r: dict):
    return (r["incident_id"], r["user_id"]) if table == "reporters" else r["id"]


def check_target_is_new(conn) -> None:
    insp = inspect(conn)
    present = set(insp.get_table_names()) & (set(models.metadata.tables) | {"alembic_version"})
    if present:
        raise MigrationError(
            "La base cible n'est pas neuve (tables déjà présentes : " + ", ".join(sorted(present)) + "). "
            "Rien n'a été écrit. Utilisez une base vide.")


def migrate(source: Path, target_url: str, skip_demo: bool = False, dry_run: bool = False) -> Report:
    report = Report()
    tgt_url = make_url(target_url)
    if tgt_url.get_backend_name() == "sqlite" and tgt_url.database and \
            Path(tgt_url.database).resolve() == source.resolve():
        raise MigrationError("La cible est la base source elle-même : refusé.")

    src = open_source_readonly(source)
    try:
        rows = {t: [dict(r) for r in src.execute(f"SELECT * FROM {t}")] for t in models.TABLE_ORDER}
    finally:
        src.close()
    report.source_counts = {t: len(v) for t, v in rows.items()}
    kept = _select_rows(rows, _demo_filters(rows, report) if skip_demo else None)
    report.expected = {t: len(v) for t, v in kept.items()}
    report.skipped = {t: report.source_counts[t] - report.expected[t] for t in models.TABLE_ORDER}

    # SQLite (tests) : mode transactionnel strict pour que le DDL soit annulable comme sous PostgreSQL
    is_sqlite = tgt_url.get_backend_name() == "sqlite"
    e = create_engine(target_url, connect_args={"autocommit": False} if is_sqlite else {})
    try:
        with e.connect() as conn:
            check_target_is_new(conn)
            conn.rollback()                    # termine la transaction de lecture ouverte par l'inspection
            tx = conn.begin()
            try:
                migrations.upgrade_on(conn, "0001")
                for t in models.TABLE_ORDER:
                    if kept[t]:
                        cols = models.LEGACY_COLUMNS[t]
                        conn.execute(models.metadata.tables[t].insert(),
                                     [{c: r[c] for c in cols} for r in kept[t]])
                if conn.dialect.name == "postgresql":
                    for t in models.TABLE_ORDER:
                        if "id" in models.LEGACY_COLUMNS[t]:
                            conn.execute(text(
                                f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), "
                                f"COALESCE((SELECT MAX(id) FROM {t}), 1), (SELECT MAX(id) FROM {t}) IS NOT NULL)"))
                # Vérification : comptes de lignes et identifiants
                for t in models.TABLE_ORDER:
                    tbl = models.metadata.tables[t]
                    report.target_counts[t] = conn.execute(select(func.count()).select_from(tbl)).scalar()
                    cols = ["incident_id", "user_id"] if t == "reporters" else ["id"]
                    got = {tuple(r) if len(r) > 1 else r[0]
                           for r in conn.execute(select(*[tbl.c[c] for c in cols]))}
                    want = {_key(t, r) for r in kept[t]}
                    if got != want:
                        raise MigrationError(f"Identifiants différents dans « {t} » après copie : tout est annulé.")
                if report.target_counts != report.expected:
                    raise MigrationError("Comptes de lignes différents après copie : tout est annulé.\n" + report.table())
                migrations.upgrade_on(conn, "head")
                if dry_run:
                    tx.rollback()
                else:
                    tx.commit()
                    report.committed = True
            except BaseException:
                if tx.is_active:
                    tx.rollback()
                raise
    finally:
        e.dispose()
    return report


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Copie SQLite (lecture seule) → PostgreSQL neuve, avec vérification.")
    p.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="base SQLite v0.3 (défaut : aquapulse_v2.db)")
    p.add_argument("--target", default=os.environ.get("AQUAPULSE_DATABASE_URL"),
                   help="URL SQLAlchemy de la base cible (défaut : AQUAPULSE_DATABASE_URL)")
    p.add_argument("--skip-demo", action="store_true", help="ne pas copier les données de démonstration")
    p.add_argument("--dry-run", action="store_true", help="tout vérifier puis annuler (rien n'est écrit)")
    a = p.parse_args(argv)
    if not a.target:
        print("Indiquez la base cible : --target ou AQUAPULSE_DATABASE_URL.", file=sys.stderr)
        return 2
    shown = make_url(a.target).render_as_string(hide_password=True)
    print(f"Source (lecture seule) : {a.source}\nCible                  : {shown}")
    try:
        r = migrate(a.source, a.target, skip_demo=a.skip_demo, dry_run=a.dry_run)
    except MigrationError as err:
        print(f"\nÉCHEC : {err}", file=sys.stderr)
        return 1
    print("\n" + r.table())
    for w in r.warnings:
        print(f"Attention : {w}")
    print("\nSimulation terminée : rien n'a été écrit." if a.dry_run else "\nCopie terminée et vérifiée.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
