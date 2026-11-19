# EcoAlert TN (ex-AquaPulse TN) — instructions pour Claude Code

Plateforme tunisienne de suivi des incidents électriques (STEG) et hydriques (SONEDE) : citoyens, agents, administrateur.
Ce dossier `aquapulse_v1.0` est la version en cours de transformation vers « EcoAlert TN 1.0 ».
**Nom du produit : EcoAlert TN** (choisi par Ahmed le 2026-11-16). Les identifiants techniques gardent « aquapulse » (variables `AQUAPULSE_*`, dossiers, dépôt) : ne pas les renommer sans raison.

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
python -m pytest                # 168 tests sur SQLite (+1 PostGIS ignoré), tous verts au 2026-11-19
.\scripts\test-postgres.ps1     # 155 tests sur PostgreSQL/PostGIS (Docker démarré)
uvicorn app.main:app --reload --env-file .env   # http://127.0.0.1:8000  ·  API : /docs
```
`backend/.env` (local, ignoré par Git) : clé de session fixe, administrateur `admin@aquapulse.tn` (mot de passe dans ce fichier), comptes de démonstration.
Mise en ligne : `render.yaml` + guide `docs/DEPLOIEMENT.md` (Render + Supabase + SMTP Brevo ; comptes à créer par Ahmed).
PostgreSQL + PostGIS local : `cd infra` puis `docker compose up -d` (mot de passe dans `infra/.env`, jamais versionné).
Utiliser PostgreSQL pour l'API : `AQUAPULSE_DATABASE_URL=postgresql+psycopg://aquapulse:…@127.0.0.1:5433/aquapulse`.
Migration d'une base SQLite v0.3 : `python -m app.sqlite_to_postgres --target <URL> --dry-run` (puis sans `--dry-run`).
Mode production strict : `AQUAPULSE_ENV=production` (refuse de démarrer si secret, CORS ou données de démo sont mal réglés — voir `backend/app/settings.py`).

## Structure actuelle
- `backend/app/` : FastAPI + SQLAlchemy 2 (SQLite en local, PostgreSQL sinon). Routeurs `public`, `auth` (dont suppression du compte citoyen), `agent` (publication, transitions, historique), `operations` (équipes, interventions, commentaires), `attachments` (photos), `beta` (bêta Android), `admin`, `green` (Green Impact, anomalies).
  - `models.py` : référence du schéma ; `migrations/` (Alembic) le suit : `0001` schéma v0.3 · `0002` authentification · `0003` cycle de vie + `incident_events` · `0004` équipes, interventions, commentaires · `0005` pièces jointes · `0006` limiteur `rate_hits` · `0007` `admin_areas` + colonnes PostGIS · `0008` bêta Android. Toute modification de schéma = nouvelle révision Alembic + `models.py` (un test vérifie qu'ils concordent). **Pas de mode batch Alembic** (sous SQLite il recrée la table et la cascade efface des lignes liées). Colonnes PostGIS calculées (PostgreSQL seulement) : listées dans `models.POSTGRES_ONLY`.
  - `db.py` : connexion ; les requêtes sont encore en SQL (`?`), communes à SQLite et PostgreSQL ; `c.insert()` renvoie l'id (`RETURNING id`). Une transaction `with db.conn()` est annulée si une exception en sort ; `c.after_commit(fn)` pour agir seulement après validation (événements temps réel).
  - `workflow.py` : états d'un incident (`state` = vérité ; `status` = libellé), transitions par rôle, notes obligatoires, historique. **Ne jamais changer `state` sans passer par `workflow.transition`.**
  - `security.py` (Argon2, JWT 15 min, TOTP), `auth_tokens.py` (renouvellement avec rotation, liens e-mail), `mailer.py` (console / SMTP), `settings.py` (environnements), `geo.py` (gouvernorats, floutage GPS, point dans polygone), `boundaries.py` (limites geoBoundaries, `locate`), `media.py` (photos réencodées en WebP, EXIF/GPS supprimés), `storage.py` (stockage privé local, Supabase en phase 8), `ratelimit.py` (limiteur partagé en base), `realtime.py` (WebSocket authentifié par message, filtré), `sqlite_to_postgres.py` (migration en lecture seule), `metrics.py` (mesures réelles du serveur, gzip), `green.py` (Green Impact, rien d'estimé), `anomalies.py` (4 règles explicables).
  - `data/boundaries/` : 24 gouvernorats + 264 délégations (geoBoundaries / OpenStreetMap, **ODbL : attribution obligatoire**, voir `SOURCE.md`) ; régénération par `scripts/build_boundaries.py`.
- `backend/tests/` : pytest (`conftest.py` crée une base temporaire et des comptes de test ; base PostgreSQL `*_test` si `AQUAPULSE_TEST_DATABASE_URL`).
- `infra/` : `docker-compose.yml` (PostgreSQL 17 + PostGIS 3.5, port 5433 local).
- `mobile/` : application Android Flutter, identifiant **`com.ecoalert.tn`**. Elle reprend toutes les fonctions du site depuis la 1.0.3 : citoyens, pages d'information, espace agent, administration (sauf l'envoi d'APK). `risk.dart` reprend les règles de `ai.js`, sans météo simulée. **Toute nouvelle fonction du site doit aussi être ajoutée à l'application.** ; `flutter test` ; mode d'emploi et signature dans `mobile/README.md`. Clé de signature hors du dépôt (`C:\Users\ahmed\.ecoalert\`), `mobile/android/key.properties` ignoré par Git : **ne jamais les versionner ni les perdre**.
- `frontend/mobile-app.html` : page `/mobile-app` (version, empreinte SHA-256, demande d'accès, téléchargement par lien signé) ; onglet « Bêta Android » dans `admin.html`.
- `frontend/` : HTML/CSS/JS sans build. `assets/site.js` (en-tête, pied de page, partenaires), `assets/common.js` (session, API), `assets/data.js` (libellés, mode démo hors ligne).
- Langues : `assets/i18n.js` (moteur FR/AR, RTL, bouton de langue) + `assets/i18n-ar.js` (dictionnaire). **Tout nouveau texte visible doit être ajouté au dictionnaire arabe.** Lien direct : `?lang=ar`.
- Logo : drapeau tunisien selon la loi organique 99-56 (`assets/img/logo-tn.svg`, icônes `app-icon-192/512.png` pour le mobile).

## Ce qui est fait (v1.0)
Copie de la v0.3 · audit · floutage GPS public · configuration par environnement + CORS · images WebP · site bilingue FR/AR avec RTL · logo drapeau.
Phase 2 (fusionnée dans `main`) : Git · SQLAlchemy + Alembic · PostgreSQL/PostGIS en Docker · migration SQLite → PostgreSQL vérifiée · authentification renforcée (JWT 15 min + renouvellement en cookie HttpOnly avec rotation, Argon2, vérification d'e-mail, mot de passe oublié, double authentification TOTP agents/admin). Dépôt GitHub privé `AhmedLakhram/aquapulse_v1.0`.
Phase 3 (branche `phase3/metier`) : cycle de vie des incidents + historique + confirmation citoyenne (anti-doublon) · équipes, interventions (date prévue, compte rendu), commentaires internes/publics · photos (stockage privé, EXIF/GPS supprimés) · WebSocket authentifié et filtré · limiteur de débit partagé en base · limites geoBoundaries + PostGIS (`/api/locate`, `/api/boundaries`, `ST_DWithin`) · API de la bêta Android (testeurs, versions, liens signés 10 min, retours ; écrans en phase 4).

## Ce qui reste (ordre conseillé — détail dans docs/AUDIT_ET_PLAN.md)
1. Fusionner `phase3/metier` dans `main` (avec l'accord d'Ahmed) ; choisir le fournisseur SMTP de production.
2. Phase 4 : frontend React + TypeScript + Vite + Tailwind + i18next (reprendre les traductions de `i18n-ar.js`), page `/mobile-app` (empreinte via `/api/beta/latest`), écrans bêta et administration des versions, contours `/api/boundaries` sur la carte avec l'attribution OpenStreetMap.
3. Phase 5–6 (branche `phase5/mobile`) : application citoyenne et espace agent faits, APK signé, en ligne sur Render (e-mails Brevo) ; reste les notifications push (Firebase). Numéro de version d'un APK par processeur = 2000 + numéro de build (arm64).
4. Phase 7 faite (Green Impact, anomalies) ; reste éventuel : historiser les mesures du serveur (aujourd'hui en mémoire depuis le démarrage), rapports PDF.
5. Phase 8 : déploiement Cloudflare Pages / Render / Supabase (stockage privé des photos et APK : `AQUAPULSE_STORAGE=supabase` à écrire), GitHub Actions, sauvegardes, chiffrement de la clé TOTP.
