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
python -m pytest                # 56 tests, tous verts au 2026-11-15
uvicorn app.main:app --reload   # http://127.0.0.1:8000  ·  API : /docs
```
Mode production strict : `AQUAPULSE_ENV=production` (refuse de démarrer si secret, CORS ou données de démo sont mal réglés — voir `backend/app/settings.py`).

## Structure actuelle
- `backend/app/` : FastAPI + SQLite (`sqlite3` brut). Routeurs `public`, `auth`, `agent`, `admin`. `settings.py` (environnements), `geo.py` (gouvernorats, floutage GPS), `realtime.py` (WebSocket).
- `backend/tests/` : pytest (`conftest.py` crée une base temporaire et des comptes de test).
- `frontend/` : HTML/CSS/JS sans build. `assets/site.js` (en-tête, pied de page, partenaires), `assets/common.js` (session, API), `assets/data.js` (libellés, mode démo hors ligne).
- Langues : `assets/i18n.js` (moteur FR/AR, RTL, bouton de langue) + `assets/i18n-ar.js` (dictionnaire). **Tout nouveau texte visible doit être ajouté au dictionnaire arabe.** Lien direct : `?lang=ar`.
- Logo : drapeau tunisien selon la loi organique 99-56 (`assets/img/logo-tn.svg`, icônes `app-icon-192/512.png` pour le mobile).

## Ce qui est fait (v1.0)
Copie de la v0.3 · audit · floutage GPS public · configuration par environnement + CORS · images WebP · tests réécrits (56/56) · site bilingue FR/AR avec RTL · logo drapeau.

## Ce qui reste (ordre conseillé — détail dans docs/AUDIT_ET_PLAN.md)
1. Phase 2 : Git + GitHub, SQLAlchemy + Alembic (mêmes tables d'abord), PostgreSQL/PostGIS local en Docker, script de migration SQLite → PostgreSQL en lecture seule, auth renforcée (JWT court + refresh, vérification e-mail, mot de passe oublié, MFA optionnelle admin/agents).
2. Phase 3 : workflow d'incident (Reported → Under Verification → Accepted → Assigned → In Progress → Resolved), historique, équipes/interventions/pièces jointes, photos (stockage privé, EXIF GPS supprimé), WebSocket authentifié et filtré, limites administratives réelles (PostGIS), tables bêta Android (testeurs, versions, téléchargements, retours).
3. Phase 4 : frontend React + TypeScript + Vite + Tailwind + i18next (reprendre les traductions de `i18n-ar.js`), page `/mobile-app`.
4. Phase 5–6 : application Flutter Android (même API), APK signé, distribution privée par URL signées courtes.
5. Phase 7 : Green Impact (mesures réelles uniquement), détection d'anomalies simple et explicable.
6. Phase 8 : déploiement Cloudflare Pages / Render / Supabase, GitHub Actions, sauvegardes.
