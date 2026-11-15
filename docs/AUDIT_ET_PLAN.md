# AquaPulse TN — Audit de la v0.3 et plan de migration vers la v1.0

> Phase 1 du cahier des charges « AquaPulse TN 1.0 ».
> Audit fait par lecture du code de `aquapulse_v0.3` (copié dans `aquapulse_v1.0`) et de la base `backend/aquapulse_v2.db` ouverte en lecture seule.
> **Les tests n'ont pas été relancés pendant cet audit** : FastAPI n'est pas installé dans l'environnement où l'audit a été fait. À relancer sur le PC : `cd backend && python -m pytest`.

---

## 1. Ce qui existe réellement

### Architecture
| Couche | Technologie | Remarques |
|---|---|---|
| Backend | FastAPI, `sqlite3` brut (pas d'ORM), Pydantic v2 | 4 routeurs : `public`, `auth`, `agent`, `admin` · sert aussi les pages HTML |
| Base | SQLite (`aquapulse_v2.db`, 53 Ko) | Schéma créé par `db.init_db()`, aucune migration versionnée |
| Frontend | 10 pages HTML + JS/CSS natifs (≈175 Ko au total) | Leaflet 1.9.4, markercluster, leaflet.heat chargés depuis cdnjs ; tuiles OpenStreetMap |
| Temps réel | WebSocket `/ws` (hub en mémoire) | Diffuse à tous les clients ; seulement `{type, id}` |
| Météo | Open-Meteo appelé **par le navigateur** | Repli sur une météo simulée, signalée comme telle |
| Mobile | **Aucune application Flutter dans le dépôt** | Le README le confirme |
| Déploiement | `_redirects` Netlify (frontend seul, mode démo) | Pas de Docker, pas de CI, pas de config Render/Cloudflare |

### Contenu de la base v0.3 (`aquapulse_v2.db`)
| Table | Lignes | Colonnes |
|---|---|---|
| `incidents` | 19 (5 official, 5 confirmed, 6 citizen, 3 ai) | id, net, kind, src, gov, place, lat, lng, level, users, eta, status, description, agent, prob, created_at, updated_at |
| `reporters` | 1 | incident_id, user_id |
| `notifications` | 0 | id, user_id, incident_id, message, created_at, is_read |
| `scheduled` | 4 | id, net, gov, place, starts_at, ends_at, why, lat, lng, created_at |
| `users` | 3 (1 admin, 1 citoyen, 1 agent STEG — tous actifs) | id, email, name, pw_hash, salt, role, matricule, status, govs, created_at, reviewed_by, reviewed_at, review_note |
| `audit` | 3 | id, ts, username, action, target, detail |

18 des 19 incidents et les 4 coupures programmées sont des **données de démonstration** (`_SEED` dans `db.py`). Elles ne doivent pas être migrées en production comme si elles étaient réelles.

### Routes API
| Route | Accès |
|---|---|
| `GET /api/health`, `/api/governorates`, `/api/incidents`, `/api/scheduled` | public |
| `POST /api/auth/register`, `/api/auth/register-agent`, `/api/auth/login` | public, limité |
| `GET /api/me`, `/api/me/reports`, `/api/me/notifications` · `POST /api/me/notifications/read` | connecté |
| `POST /api/reports` | connecté (10/h) |
| `GET /api/agent/incidents` · `POST /api/incidents` · `PATCH /api/incidents/{id}` · `POST /api/scheduled` | agent STEG/SONEDE/admin, périmètre appliqué |
| `GET /api/admin/users`, `/stats`, `/audit` · `POST /api/admin/users/{id}/approve|reject|suspend|reactivate` · `PUT /api/admin/users/{id}/govs` | admin |
| `WS /ws` | public |

### Logique métier à conserver (elle est bonne)
- Quatre natures d'information séparées : `official`, `confirmed`, `citizen`, `ai` — une prévision IA ne peut pas devenir un incident (`PATCH` refusé avec 409).
- Regroupement des signalements : même type, ≤ 300 m, ≤ 6 h → un seul incident ; niveau selon le nombre de **comptes distincts** (≥ 5 moyen, ≥ 15 élevé).
- Comptes agents : matricule obligatoire, statut `pending` jusqu'à validation admin ; STEG limité à l'électricité, SONEDE à l'eau, plus un périmètre de gouvernorats (`check_scope`).
- Rôle et statut relus en base à chaque requête (suspension immédiate).
- Mots de passe PBKDF2-SHA256 200 000 itérations + sel individuel ; anti-énumération par temps constant au login ; verrouillage après 5 échecs / 15 min.
- Notifications aux citoyens ayant signalé un incident quand l'agent le confirme ou change son statut.
- Journal d'audit sur les actions agents et admin.
- `_assert_compatible` : refuse de toucher une base dont la structure diffère (bon réflexe à garder pendant la migration).
- 42 fonctions de test (`test_api.py`, `test_auth_matricule.py`, `test_db_safety.py`).

---

## 2. Problèmes relevés

### Sécurité et vie privée (priorité haute)
1. **Coordonnées GPS exactes publiques** : `GET /api/incidents` renvoie `lat`/`lng` exacts des signalements citoyens, ce qui peut révéler le domicile d'un habitant. Exigence §6 non respectée.
2. **Données de démonstration actives par défaut** : `AQUAPULSE_SEED` vaut `1` si la variable n'est pas définie → une production oubliée afficherait 18 faux incidents comme réels.
3. **Mot de passe admin imprimé dans les logs** au premier démarrage : sur Render, les logs sont conservés et visibles par toute personne ayant accès au service.
4. **Clé de signature aléatoire si `AQUAPULSE_SECRET` absent** : déconnexion de tous à chaque redémarrage, et aucun refus de démarrer en production.
5. **Jeton maison** (HMAC sur JSON base64) stocké en `localStorage` : vulnérable au vol en cas de XSS ; pas de révocation ni de rotation ; pas de refresh token.
6. **Aucun CORS configuré** : dès que le frontend sera sur Cloudflare Pages et l'API sur Render (domaines différents), soit rien ne marchera, soit quelqu'un mettra `*` en urgence.
7. **WebSocket non authentifié et non filtré** : tout le monde reçoit tous les événements (pas de filtrage par réseau / gouvernorat / utilisateur).
8. **Limiteurs de débit en mémoire** : remis à zéro à chaque redémarrage et faux dès qu'il y a plusieurs instances.
9. **Pas de vérification d'e-mail ni de récupération de mot de passe** (seulement `manage.py` en ligne de commande).
10. **Pas de Content-Security-Policy** ; scripts tiers chargés depuis cdnjs sans `integrity` (SRI) à vérifier.
11. **Logos STEG, SONEDE et Tunisie Telecom** présents dans `assets/img` : à n'utiliser qu'avec une autorisation écrite (§12).

### Modèle de données
12. **Pas de workflow d'intervention** : `status` est un texte libre ; « Résolu » est une chaîne magique comparée dans plusieurs requêtes. Le cycle `Reported → Under Verification → Accepted → Assigned → In Progress → Resolved` n'existe pas.
13. **Pas d'historique par incident** : seul le journal d'audit global garde une trace, sans valeurs avant/après.
14. **Pas d'équipes, d'interventions, de pièces jointes, de commentaires, de rapport de résolution.**
15. **Gouvernorat = centre le plus proche** (`nearest_gov`) : faux près des limites (ex. Ben Arous / Tunis). Il faut des polygones administratifs réels (PostGIS `ST_Contains`).
16. `govs` stocké en texte `"Tunis,Sfax"` au lieu d'une table de liaison ; `eta` en texte libre au lieu d'une date.
17. Les coupures programmées ne peuvent être ni modifiées ni annulées.
18. Pas de clé étrangère `notifications.incident_id → incidents.id`.

### Technique
19. `sqlite3` synchrone ouvert à chaque requête, pas d'ORM, pas d'Alembic → migration vers PostgreSQL non triviale.
20. Logique métier mélangée aux routes (le regroupement est dans `public.py`, les notifications dans `agent.py`).
21. Pas de pagination (`LIMIT 2000` fixe), pas d'en-têtes de cache HTTP.
22. Pas de logs structurés, pas de gestion d'erreurs centralisée.
23. Frontend : pas de build, pas de traduction arabe ni RTL, pas de tests front.
24. « AquaPulse AI » : règles pondérées côté navigateur, présentées honnêtement comme non-modèle — à garder honnête, mais aucune donnée réelle pour entraîner un modèle aujourd'hui.

### Composants manquants (par rapport au cahier des charges)
Application Flutter · système bêta Android (testeurs, versions APK, téléchargement signé) · Blackout Monitoring en module séparé · Green Impact Engine · détection d'anomalies · rapports PDF · photos · FCM · i18n FR/AR · Docker · CI/CD · environnements séparés · sauvegardes.

---

## 3. Plan de migration

Principe : **chaque phase laisse une application qui démarre et dont les tests passent**. La v0.3 reste intacte dans son dossier.

### Phase 2 — Fondations (backend d'abord)
1. Initialiser Git dans `aquapulse_v1.0` + `.gitignore` (bases, `.env`, keystores, `.venv`).
2. Structure cible :
   ```
   aquapulse_v1.0/
   ├── backend/        FastAPI · SQLAlchemy 2 · Alembic · services/ séparés des routes
   ├── web/            React + TypeScript + Vite + Tailwind + i18next (FR/AR, RTL)
   ├── mobile/         Flutter (Android)
   ├── legacy-frontend/  ancien frontend HTML, gardé tant que web/ n'est pas à parité
   ├── infra/          Dockerfile, docker-compose (Postgres+PostGIS local), render.yaml
   ├── docs/
   └── .github/workflows/
   ```
3. Configuration par environnement (`pydantic-settings`) : `local`, `staging`, `production`. En production, refuser de démarrer si `SECRET`, `DATABASE_URL` ou `CORS_ORIGINS` manquent, et forcer `SEED=0`.
4. Passer à SQLAlchemy + Alembic, **avec les mêmes tables qu'aujourd'hui** dans la première migration, puis faire repasser les 42 tests sur SQLite **et** sur PostgreSQL (docker-compose).
5. Script `migrate_sqlite_to_postgres.py` : lit la base SQLite en lecture seule (`mode=ro`), copie dans PostgreSQL, compare les comptes de lignes, n'écrase jamais rien ; option `--skip-demo` pour exclure les données de démonstration.
6. Authentification : JWT court (15 min) + refresh token en cookie HttpOnly pour le web, Bearer pour le mobile ; vérification e-mail ; mot de passe oublié ; MFA TOTP optionnel pour admin et agents. Les hachages PBKDF2 existants restent valides (vérification puis re-hachage en Argon2 à la connexion suivante).

### Phase 3 — Backend métier
- Machine d'états des incidents (enum + transitions autorisées par rôle) et table `incident_events` (historique avant/après).
- Tables `teams`, `interventions`, `attachments`, `comments` ; ETA en date.
- PostGIS : colonne `geography(Point)`, index GiST, polygones des 24 gouvernorats et des délégations (source à choisir et à citer — ex. données ouvertes INS / OSM).
- Réponses publiques : coordonnées arrondies (≈ 500 m) ou centroïde de zone ; coordonnées exactes réservées aux agents du bon organisme.
- Photos : upload vers Supabase Storage privé, contrôle type/taille, suppression des métadonnées EXIF (GPS).
- WebSocket authentifié avec abonnements filtrés (réseau, gouvernorat).
- Limiteur de débit partagé (Postgres ou Redis selon l'hébergement).
- Modules bêta Android : `beta_testers`, `app_releases`, `downloads`, `feedback` ; URL signées courtes.

### Phase 4 — Web React
Priorité : site public + carte nationale → tableaux STEG/SONEDE → admin → espace citoyen. Choix carto à trancher : garder Leaflet (léger, déjà maîtrisé) ou passer à MapLibre GL (rendu vectoriel, mais plus lourd). Page `/mobile-app`.

### Phase 5 — Flutter Android · Phase 6 — Bêta privée
App Flutter sur la même API (login, signalement GPS + photo, suivi, notifications FCM). APK signé, keystore hors Git, empreinte SHA-256 publiée sur `/mobile-app`. **Aucune publication Google Play / App Store.**

### Phase 7 — Green IT et IA
Mesures réelles uniquement (poids des pages, requêtes, temps de requêtes SQL, cache). Indicateurs d'anomalies simples et explicables (hausse inhabituelle par gouvernorat). Aucun modèle prédictif annoncé sans jeu d'évaluation.

### Phase 8 — Déploiement
Cloudflare Pages (web) · Render (API, WSS) · Supabase (PostgreSQL + PostGIS + Storage) · GitHub Actions (tests + build) · sauvegardes Supabase et procédure de restauration testée.

---

## 4. Décisions à prendre par l'équipe
1. Garder Leaflet ou passer à MapLibre GL ?
2. Source des limites administratives (gouvernorats + délégations).
3. Nom de domaine de production.
4. Autorisation d'utiliser les logos STEG / SONEDE / Tunisie Telecom : oui ou non (sinon, noms seulement).
5. Comptes Supabase, Render, Cloudflare, Firebase : qui les crée et détient les accès.
