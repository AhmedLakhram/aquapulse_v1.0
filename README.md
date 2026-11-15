# AquaPulse TN — v1.0 (en développement)

> Dossier de travail v1.0, copié depuis `aquapulse_v0.3` (qui reste intact).
> Suivi des changements : `CHANGELOG.md` · audit et plan : `docs/AUDIT_ET_PLAN.md` · réglages : `backend/.env.example`.
> Pour continuer avec Claude Code : `docs/PROMPT_CLAUDE_CODE.md` (le contexte est dans `CLAUDE.md`).
> Nouveau en v1.0 : site bilingue français/arabe (RTL), logo drapeau tunisien, positions des citoyens floutées pour le public (≈ 500 m), mode production strict (`AQUAPULSE_ENV=production`), CORS configurable, images WebP.

*Le reste de ce document décrit la base héritée de la v0.3.*


Supervision des incidents électriques (STEG) et hydriques (SONEDE) en Tunisie :
carte publique, comptes citoyens, espace agents (avec matricule), administration.

```
aquapulse/
├── backend/                     API FastAPI + SQLite + WebSocket
│   ├── app/
│   │   ├── main.py              assemblage de l'application + pages
│   │   ├── routers/             public.py · auth.py · agent.py · admin.py
│   │   ├── deps.py              utilisateur courant, rôles, périmètre, limiteurs
│   │   ├── schemas.py           validation des requêtes (mots de passe, matricules…)
│   │   ├── security.py          hachage des mots de passe, jetons signés
│   │   ├── db.py                schéma SQLite, données de démonstration
│   │   ├── realtime.py          diffusion WebSocket
│   │   ├── geo.py               gouvernorats, distances
│   │   └── manage.py            changer un mot de passe en ligne de commande
│   ├── tests/                   37 tests pytest
│   └── requirements.txt
├── frontend/
│   ├── index.html               accueil (état des réseaux, services, partenaires envisagés)
│   ├── carte.html               carte nationale : zones touchées, programmées, thermique, heatmap, risque IA
│   ├── electricite.html · eau.html   pages réseau (STEG / SONEDE)
│   ├── ia.html                  AquaPulse AI : météo et indice de risque expliqué
│   ├── interruptions.html       calendrier des coupures programmées
│   ├── apropos.html             projet, comptes, FAQ, limites
│   ├── login.html               connexion / compte citoyen / demande de compte agent
│   ├── agent.html               espace STEG et SONEDE
│   ├── admin.html               espace administrateur
│   └── assets/                  common.js/css (session, API) · site.js/css (design, en-tête) · data.js · ai.js · sector.js
├── INTEGRATION.md               comment l'ajouter à un projet existant
└── README.md
```

## Lancer

```bash
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Ouvrir http://127.0.0.1:8000 · documentation de l'API : http://127.0.0.1:8000/docs

**Au premier démarrage**, un compte administrateur est créé et son mot de passe s'affiche **une seule fois**
dans le terminal. Notez-le. Pour le choisir vous-même :
`AQUAPULSE_ADMIN_EMAIL=... AQUAPULSE_ADMIN_PASSWORD=...` avant de lancer.
Tests : `cd backend && python -m pytest`

## Comptes

| Type | Création | Accès |
|---|---|---|
| **Citoyen** | Inscription libre (page « Compte citoyen »), actif tout de suite | Signaler un incident, suivre ses signalements, recevoir des notifications |
| **Agent STEG / SONEDE** | Demande avec **matricule professionnel obligatoire** → compte **en attente** → **validé par l'administrateur** | Espace agent : uniquement son réseau (STEG = électricité, SONEDE = eau) et son périmètre géographique |
| **Administrateur** | Créé au démarrage, jamais par inscription | Validation/refus des agents, suspension, périmètres, journal d'audit, statistiques |

- **Chaque compte a son propre mot de passe**, haché individuellement (PBKDF2 + sel). Il n'existe plus de mot de passe partagé.
- La connexion se fait par **e-mail + mot de passe** pour tous les types de compte ; le rôle vient de la base, pas du client.
- Le rôle et le statut sont relus **à chaque requête** : une suspension coupe l'accès immédiatement.
- Changer un mot de passe (admin, ou compte oublié) : `python -m app.manage set-password adresse@email.tn`

## Variables d'environnement

| Variable | Rôle |
|---|---|
| `AQUAPULSE_SECRET` | Clé de signature des sessions. **À fixer en production** (sinon tout le monde est déconnecté à chaque redémarrage). |
| `AQUAPULSE_DB` | Chemin de la base SQLite (par défaut `backend/aquapulse.db`). |
| `AQUAPULSE_ADMIN_EMAIL`, `AQUAPULSE_ADMIN_PASSWORD` | Compte administrateur initial. |
| `AQUAPULSE_SEED=0` | Ne pas insérer les 18 incidents de démonstration. |
| `AQUAPULSE_DEMO_USERS=1` | Crée 3 comptes d'essai (citoyen, agent STEG, agent SONEDE), mots de passe aléatoires distincts affichés une fois. |
| `AQUAPULSE_MATRICULE_STEG`, `AQUAPULSE_MATRICULE_SONEDE` | Expression régulière du format de matricule (par défaut : 4 à 20 caractères A-Z, 0-9, `-`, `/`). |

## API (résumé)

| Route | Accès |
|---|---|
| `GET /api/incidents`, `/api/scheduled`, `/api/governorates` | public |
| `POST /api/auth/register` · `/api/auth/register-agent` · `/api/auth/login` | public (limité) |
| `GET /api/me`, `/api/me/reports`, `/api/me/notifications` · `POST /api/me/notifications/read` | compte connecté |
| `POST /api/reports` | **citoyen connecté**, 10/heure |
| `GET /api/agent/incidents` · `POST /api/incidents` · `PATCH /api/incidents/{id}` · `POST /api/scheduled` | agent (périmètre appliqué) |
| `GET /api/admin/users`, `/stats`, `/audit` · `POST /api/admin/users/{id}/approve\|reject\|suspend\|reactivate` · `PUT /api/admin/users/{id}/govs` | administrateur |
| `WS /ws` | événements `incident_created`, `incident_updated`, `scheduled_created` |

Les clients mobiles (Flutter) utilisent les mêmes routes : `POST /api/auth/login` renvoie un `token`
à envoyer ensuite dans l'en-tête `Authorization: Bearer <token>`.

## Règles métier appliquées

- Quatre natures d'information distinctes : `official`, `confirmed`, `citizen`, `ai`.
- Un signalement citoyen reste « non confirmé » tant qu'un agent ne l'a pas confirmé ; l'agent le confirme ou le publie en annonce officielle, puis **les citoyens qui l'ont signalé sont notifiés**.
- Regroupement : signalements du même type à moins de 300 m et 6 h = un seul incident ; le niveau dépend du nombre de **comptes distincts** (≥ 5 modéré, ≥ 15 élevé).
- Une prévision IA ne peut jamais être convertie en incident réel par l'API.

## Ce qui est vérifié, et ce qui ne l'est pas

Vérifié : 37 tests automatiques, plus un parcours complet dans un vrai navigateur
(inscription citoyen → signalement → demande agent → validation admin → confirmation par l'agent → notification
reçue en temps réel → suspension → journal d'audit), 28 contrôles sans erreur JavaScript.

**Limites à connaître**
- Le matricule est contrôlé **sur son format**, pas contre une liste officielle STEG/SONEDE : c'est l'administrateur qui doit le vérifier avant de valider. Si vous obtenez un fichier ou une API de matricules, il suffit de l'ajouter à `register_agent`.
- Pas de vérification de l'adresse e-mail à l'inscription, ni de « mot de passe oublié » par e-mail (uniquement `manage.py`).
- La session est conservée dans le navigateur (`localStorage`), valable 8 h ; pas de cookie HttpOnly.
- Pas de HTTPS intégré : à placer derrière un reverse proxy (nginx, Caddy) en production.
- Les prévisions IA et les 18 incidents sont des **données de démonstration** ; pas de modèle réel.
- Pas encore : envoi de photos, notifications push Android (FCM), application Flutter, dashboard IA.


## Nouveautés v0.3

- **Site multi-pages** : Accueil, Carte nationale, Électricité & STEG, Eau & SONEDE, AquaPulse AI, Interruptions, À propos.
  En-tête et pied de page communs, transitions entre pages, préchargement au survol, cache de 45 s des données.
- **Carte** : panneau « Couches » (choix mémorisé) — zones touchées (cercle proportionnel aux utilisateurs concernés,
  400 m à 5 km, pointillés si non confirmé), zones d'interruptions programmées, carte thermique de température,
  heatmap de densité, zones à risque IA. Lien direct : `/carte?net=water`, `/carte?gov=Sfax`, `/carte?layer=temp,risk`.
- **Météo** : Open-Meteo, appelée par le navigateur (internet requis), mise en cache 30 min. Si le service ne répond pas,
  une météo simulée est affichée et signalée comme telle.
- **AquaPulse AI** : indice de risque 0–100 par gouvernorat et par réseau, règles pondérées publiques (page /ia).
  Ce n'est pas un modèle entraîné ni une probabilité.
- **Partenaires envisagés** (défilement horizontal) : noms seulement, sans logo, aucun partenariat officiel.
