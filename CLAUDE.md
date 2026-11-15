# AquaPulse TN — instructions pour Claude Code

Plateforme tunisienne de suivi des incidents électriques (STEG) et hydriques (SONEDE) : citoyens, agents, administrateur.
Ce dossier `aquapulse_v1.0` est la version en cours de transformation vers « AquaPulse TN 1.0 ».

- Cahier des charges complet : `docs/CAHIER_DES_CHARGES.md`
- Audit de la v0.3 et plan par phases : `docs/AUDIT_ET_PLAN.md`
- Historique des changements : `CHANGELOG.md` (à tenir à jour à chaque étape)

## Règles absolues
- **Ne jamais modifier** le dossier voisin `../aquapulse_v0.3` (version de référence) ni le dossier `../aquapulse`.
- Ne jamais écraser ni supprimer `backend/aquapulse_v2.db` : c'est la source de migration. Toute migration lit en lecture seule.
- Ne jamais inventer de données (mesures réseau, consommation, partenaires, précision d'un modèle IA).
- Ne jamais affirmer qu'un test passe sans l'avoir exécuté. Lancer `python -m pytest` dans `backend/` après chaque changement backend.
- Aucun secret dans le code ni dans Git (clés, mots de passe, keystore Android). Utiliser des variables d'environnement (`backend/.env.example`).
- Ne pas publier l'application Android sur Google Play ni l'App Store (bêta privée par la page `/mobile-app` uniquement).
- Positions GPS des citoyens : jamais exactes dans une réponse publique (`geo.blur`, `db.row_to_public_incident`). Les agents habilités voient la position exacte.
- Logos d'organismes (STEG, SONEDE, Tunisie Telecom, autres partenaires) : uniquement avec accord écrit ; toujours afficher « partenaires envisagés ».
- **Confidentialité du projet** : le dépôt GitHub doit rester **privé** (participation au hackathon pas encore faite, idée susceptible d'être cédée à l'État). Ne jamais rendre le dépôt public, ni publier le code, les docs ou l'idée ailleurs (gist, forum, site public) sans accord explicite d'Ahmed.
- Travailler phase par phase. Chaque phase doit laisser une application qui démarre et des tests qui passent.

## Lancer
```powershell
cd backend
.venv\Scripts\activate          # créer avant : python -m venv .venv ; pip install -r requirements.txt
python -m pytest                # 98 tests sur SQLite, tous verts au 2026-11-15
.\scripts\test-postgres.ps1     # les mêmes 98 tests sur PostgreSQL (Docker démarré)
uvicorn app.main:app --reload   # http://127.0.0.1:8000  ·  API : /docs
```
PostgreSQL + PostGIS local : `cd infra` puis `docker compose up -d` (mot de passe dans `infra/.env`, jamais versionné).
Utiliser PostgreSQL pour l'API : `AQUAPULSE_DATABASE_URL=postgresql+psycopg://aquapulse:…@127.0.0.1:5433/aquapulse`.
Migration d'une base SQLite v0.3 : `python -m app.sqlite_to_postgres --target <URL> --dry-run` (puis sans `--dry-run`).
Mode production strict : `AQUAPULSE_ENV=production` (refuse de démarrer si secret, CORS ou données de démo sont mal réglés — voir `backend/app/settings.py`).

## Structure actuelle
- `backend/app/` : FastAPI + SQLAlchemy 2 (SQLite en local, PostgreSQL sinon). Routeurs `public`, `auth`, `agent`, `admin`.
  - `models.py` : référence du schéma ; `migrations/` (Alembic) le suit : `0001` = schéma v0.3, `0002` = authentification. Toute modification de schéma = nouvelle révision Alembic + `models.py` (un test vérifie qu'ils concordent). **Pas de mode batch Alembic** (sous SQLite il recrée la table et la cascade efface des lignes liées).
  - `db.py` : connexion ; les requêtes sont encore en SQL (`?`), communes à SQLite et PostgreSQL ; `c.insert()` renvoie l'id (`RETURNING id`). Une transaction `with db.conn()` est annulée si une exception en sort.
  - `security.py` (Argon2, JWT 15 min, TOTP), `auth_tokens.py` (renouvellement avec rotation, liens e-mail), `mailer.py` (console / SMTP), `settings.py` (environnements), `geo.py` (gouvernorats, floutage GPS), `realtime.py` (WebSocket), `sqlite_to_postgres.py` (migration en lecture seule).
- `backend/tests/` : pytest (`conftest.py` crée une base temporaire et des comptes de test ; base PostgreSQL `*_test` si `AQUAPULSE_TEST_DATABASE_URL`).
- `infra/` : `docker-compose.yml` (PostgreSQL 17 + PostGIS 3.5, port 5433 local).
- `frontend/` : HTML/CSS/JS sans build. `assets/site.js` (en-tête, pied de page, partenaires), `assets/common.js` (session, API), `assets/data.js` (libellés, mode démo hors ligne).
- Langues : `assets/i18n.js` (moteur FR/AR, RTL, bouton de langue) + `assets/i18n-ar.js` (dictionnaire). **Tout nouveau texte visible doit être ajouté au dictionnaire arabe.** Lien direct : `?lang=ar`.
- Logo : drapeau tunisien selon la loi organique 99-56 (`assets/img/logo-tn.svg`, icônes `app-icon-192/512.png` pour le mobile).

## Ce qui est fait (v1.0)
Copie de la v0.3 · audit · floutage GPS public · configuration par environnement + CORS · images WebP · site bilingue FR/AR avec RTL · logo drapeau.
Phase 2 (branche `phase2/fondations`) : Git · SQLAlchemy + Alembic · PostgreSQL/PostGIS en Docker · migration SQLite → PostgreSQL vérifiée · authentification renforcée (JWT 15 min + renouvellement en cookie HttpOnly avec rotation, Argon2, vérification d'e-mail, mot de passe oublié, double authentification TOTP agents/admin).

## Ce qui reste (ordre conseillé — détail dans docs/AUDIT_ET_PLAN.md)
1. Fin de phase 2 : publier le dépôt sur GitHub **en privé** ; choisir le fournisseur SMTP de production.
2. Phase 3 : workflow d'incident (Reported → Under Verification → Accepted → Assigned → In Progress → Resolved), historique, équipes/interventions/pièces jointes, photos (stockage privé, EXIF GPS supprimé), WebSocket authentifié et filtré, limites administratives réelles (PostGIS), tables bêta Android (testeurs, versions, téléchargements, retours).
3. Phase 4 : frontend React + TypeScript + Vite + Tailwind + i18next (reprendre les traductions de `i18n-ar.js`), page `/mobile-app`.
4. Phase 5–6 : application Flutter Android (même API), APK signé, distribution privée par URL signées courtes.
5. Phase 7 : Green Impact (mesures réelles uniquement), détection d'anomalies simple et explicable.
6. Phase 8 : déploiement Cloudflare Pages / Render / Supabase, GitHub Actions, sauvegardes.
