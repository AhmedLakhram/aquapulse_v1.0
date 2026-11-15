# Continuer AquaPulse TN avec Claude Code

## 1. Installer Claude Code (une seule fois)
Option simple : l'application **Claude Desktop** → onglet « Code », puis choisir le dossier `aquapulse_v1.0`.

Option terminal (PowerShell, pas besoin d'être administrateur) :
```powershell
irm https://claude.ai/install.ps1 | iex
```
Fermer et rouvrir PowerShell, puis vérifier : `claude --version`.
Recommandé : installer aussi Git for Windows (https://git-scm.com/downloads/win), utile pour Git et GitHub.

## 2. Ouvrir le projet
```powershell
cd C:\Users\ahmed\OneDrive\Desktop\aquapulse\aquapulse_v1.0
claude
```
Au premier lancement, se connecter avec son compte Claude. Claude Code lit automatiquement `CLAUDE.md` (contexte et règles du projet).

## 3. Premier message à coller

```
Tu reprends le projet AquaPulse TN dans ce dossier (aquapulse_v1.0).
Lis d'abord CLAUDE.md, docs/CAHIER_DES_CHARGES.md, docs/AUDIT_ET_PLAN.md et CHANGELOG.md.

Ensuite :
1. Vérifie l'état : active backend\.venv, lance `python -m pytest` dans backend et dis-moi le résultat.
2. Propose-moi un plan court pour terminer la PHASE 2 (Git + GitHub, SQLAlchemy + Alembic avec
   les mêmes tables qu'aujourd'hui, PostgreSQL/PostGIS en Docker pour le local, script de migration
   SQLite → PostgreSQL en lecture seule avec comparaison des comptes de lignes, authentification
   renforcée). Attends mon accord avant de commencer.
3. Pendant le travail : une étape à la fois, tests lancés après chaque étape, CHANGELOG.md mis à jour,
   aucun secret dans le code, jamais toucher ../aquapulse_v0.3 ni backend/aquapulse_v2.db.
4. Tout nouveau texte visible du site doit aussi être ajouté en arabe dans frontend/assets/i18n-ar.js.

Pose-moi des questions seulement pour les décisions qui m'appartiennent (comptes Supabase/Render/
Cloudflare/Firebase, nom de domaine, logos autorisés, Leaflet ou MapLibre).
```

## 4. Messages suivants (une phase à la fois)
Quand une phase est terminée et que les tests passent, envoyer par exemple :

- **Phase 3 — backend métier**
  « Passe à la phase 3 du plan : workflow complet des incidents avec historique, équipes et interventions,
  photos sécurisées, WebSocket filtré, limites administratives réelles avec PostGIS, et tables de la bêta
  Android (testeurs, versions APK, téléchargements, retours). Plan d'abord, puis étape par étape. »

- **Phase 4 — site React**
  « Passe à la phase 4 : nouveau frontend React + TypeScript + Vite + Tailwind + i18next dans un dossier web/,
  à parité avec l'ancien site (reprendre les traductions de i18n-ar.js), en commençant par le site public
  et la carte nationale. Garde l'ancien frontend tant que le nouveau n'est pas complet. Ajoute la page /mobile-app. »

- **Phase 5 — application mobile Flutter**
  « Passe à la phase 5 : crée l'application Flutter Android dans mobile/, branchée sur la même API.
  Écrans : connexion/inscription, carte, signalement avec GPS et photo, mes signalements, notifications (FCM),
  français et arabe (RTL). Icône : frontend/assets/img/app-icon-512.png (drapeau). Explique-moi comment
  installer Flutter et Android Studio sur Windows si ce n'est pas fait. »

- **Phase 6 — bêta privée Android**
  « Passe à la phase 6 : APK signé (keystore hors Git, mots de passe en variables d'environnement, empreinte
  SHA-256), gestion des testeurs par l'admin, téléchargement par URL signée courte. Pas de Google Play. »

- **Phase 7 — Green IT et IA** puis **Phase 8 — déploiement** : même principe, en suivant docs/AUDIT_ET_PLAN.md.

## Bon à savoir
- Claude Code demande la permission avant de modifier des fichiers ou de lancer des commandes : lire, puis accepter.
- En cas de doute, demander « montre-moi ce que tu as changé » ou « lance les tests ».
- Documentation officielle : https://code.claude.com/docs/en/quickstart
