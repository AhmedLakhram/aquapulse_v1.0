# Intégrer AquaPulse dans votre projet existant

Je n'ai pas vu le code de votre projet actuel. Ce guide est donc volontairement **prudent** : il avance par
étapes, et chaque étape peut être annulée. Si vous m'envoyez l'arborescence de votre projet
(`tree` ou la liste des dossiers) et votre fichier principal FastAPI, je vous donne l'étape 3 sur mesure.

## Étape 0 — Sauvegarder (obligatoire)

Avant toute chose, copiez tout votre projet, **base de données `.db` comprise** :

```bash
cp -r MonProjet MonProjet_SAUVEGARDE        # ou : git add -A && git commit -m "avant AquaPulse v0.2"
```

## Étape 1 — Décompresser à côté, jamais par-dessus

Dézippez `aquapulse.zip` dans un **dossier séparé** (par exemple `Téléchargements/aquapulse`).
Ne copiez rien dans votre projet pour l'instant : un copier-coller « fusionner et remplacer »
écraserait vos fichiers s'ils portent les mêmes noms (`main.py`, `index.html`, `README.md`…).

## Étape 2 — Le tester seul (5 minutes)

```bash
cd aquapulse/backend
python -m venv .venv && source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --port 8001
```

Ouvrez http://127.0.0.1:8001. Notez le mot de passe administrateur affiché dans le terminal.
Vérifiez que tout fonctionne : inscription, connexion agent, validation, carte.
Votre projet actuel n'a pas été touché et reste sur son port habituel.

> AquaPulse utilise **son propre fichier** `backend/aquapulse.db`. Il ne lit ni ne modifie votre base
> existante. S'il est pointé par erreur vers une base qui contient déjà une table `users` ou
> `incidents` d'une autre structure, il **refuse de démarrer** avec un message explicite et ne change rien.

## Étape 3 — Choisir comment l'intégrer

### Option A (la plus simple) — Garder les deux applications côte à côte

Vous gardez votre projet tel quel et AquaPulse tourne en parallèle (autre port, ou autre sous-domaine).
Aucun conflit possible. Recommandée tant que vos anciennes pages et AquaPulse coexistent.

### Option B — Remplacer l'interface et le backend par ceux-ci

C'est la bonne option si AquaPulse doit devenir **le** projet. Dans votre dossier de projet :

1. Renommez l'ancien dossier (`MonProjet` → `MonProjet_ancien`), ne le supprimez pas.
2. Placez le dossier `aquapulse/` à la place.
3. Si vos anciennes données doivent être conservées (incidents, comptes), il faut les **migrer vers le nouveau schéma**
   (tables `incidents`, `users`, `scheduled`, voir `backend/app/db.py`). Envoyez-moi la structure de vos
   tables actuelles et j'écris le script de migration ; ne copiez pas la base à la main.

### Option C — Ajouter les routes AquaPulse dans votre application FastAPI existante

À n'envisager que si votre `main.py` est déjà en FastAPI. Points d'attention :

1. Copiez `backend/app/` sous un **autre nom** dans votre projet, par exemple `monprojet/aquapulse/`
   (pas `app/`, qui existe sans doute déjà), puis remplacez dans ces fichiers les imports `from . import …`
   si vous changez la hiérarchie.
2. Dans votre `main.py` :
   ```python
   from aquapulse.routers import public, auth, agent, admin
   from aquapulse import db as aquapulse_db

   @app.on_event("startup")          # ou votre mécanisme « lifespan » existant
   def _aquapulse_init():
       aquapulse_db.init_db()

   for r in (public, auth, agent, admin):
       app.include_router(r.router)
   ```
3. **Conflits de routes** : si vous avez déjà `/api/auth/login`, `/api/incidents` ou `/api/me`, FastAPI
   garde la première déclarée. Renommez les vôtres ou ajoutez un préfixe aux routeurs AquaPulse
   (`app.include_router(auth.router, prefix="/aquapulse")`) — dans ce cas, mettez aussi à jour les
   chemins `/api/...` dans `frontend/assets/common.js` et les pages HTML.
4. Le WebSocket `/ws` et les pages `/`, `/login`, `/agent`, `/admin` sont dans `main.py` d'AquaPulse : reprenez-les
   ou changez leurs chemins s'ils entrent en conflit.
5. **Votre ancienne table `users`** : ne la remplacez pas. AquaPulse refusera de démarrer sur une base
   où `users` a une autre structure (voir étape 2). Gardez `AQUAPULSE_DB` sur un fichier distinct.

## Étape 4 — Les fichiers du site web

Les 4 pages et le dossier `assets/` vont ensemble (`/static/assets/common.js` est appelé par toutes les pages).
Gardez la structure `frontend/` telle quelle, servie par FastAPI sous `/static`. Si votre site actuel est servi
par un autre serveur (nginx, Live Server…), configurez-le pour **rediriger `/api` et `/ws` vers FastAPI**, sinon
les pages ne trouveront pas l'API.

## Étape 5 — Application Flutter

Elle n'est pas dans ce livrable. Elle se connectera à la même API :
`POST /api/auth/login` → `token` → en-tête `Authorization: Bearer <token>` sur les autres appels.
Sur l'émulateur Android, l'adresse de votre PC est `http://10.0.2.2:8000` (pas `localhost`).

## Avant de mettre en ligne

- Définir `AQUAPULSE_SECRET` (valeur longue et aléatoire, jamais dans Git).
- Changer le mot de passe administrateur initial (`python -m app.manage set-password …`).
- HTTPS obligatoire (reverse proxy) : les mots de passe circulent dans les requêtes.
- Planifier une sauvegarde régulière de `aquapulse.db`.
- Ajouter `aquapulse.db*` et `.venv/` à votre `.gitignore` (c'est déjà fait dans celui fourni).

## Revenir en arrière

Rien n'a été modifié dans votre projet tant que vous êtes à l'étape 2. Après les options B ou C, revenez à
`MonProjet_SAUVEGARDE`, ou `git checkout .` si vous aviez fait un commit à l'étape 0.
