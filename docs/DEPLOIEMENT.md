# Mettre EcoAlert TN en ligne (Render + Supabase)

Résultat : le site et l'API à une adresse HTTPS (ex. `https://ecoalert-tn.onrender.com`), l'application Android
téléchargeable par les testeurs acceptés depuis la page `/mobile-app`. **Aucune publication sur Google Play.**

Les comptes sont à créer par Ahmed (ils sont à son nom). Les valeurs secrètes (mots de passe, clés) se
collent **directement dans les tableaux de bord** de Render et Supabase, jamais dans Git ni dans un message.

## 1. Supabase (base de données + fichiers privés) — environ 10 minutes
1. Créer un compte sur <https://supabase.com> (bouton « Continue with GitHub »).
2. **New project** : nom `ecoalert-tn`, région **Central EU (Frankfurt)**, choisir un mot de passe de base
   fort et le garder dans un gestionnaire de mots de passe.
3. **Database → Extensions** : chercher `postgis` et l'activer.
4. **Storage → New bucket** : nom `ecoalert-private`, **Public bucket : désactivé** (privé).
5. Noter, sans les envoyer à personne :
   - **Project Settings → Data API → Project URL** (`https://xxxx.supabase.co`) ;
   - **Project Settings → API Keys → Secret keys** (`sb_secret_…`), ou dans l'onglet *Legacy API Keys* la clé
     `service_role` (clé secrète : serveur uniquement ; les deux fonctionnent) ;
   - **Connect → Connection string → Transaction pooler** (port 6543). La transformer en
     `postgresql+psycopg://postgres.xxxx:MOT_DE_PASSE@aws-0-eu-central-1.pooler.supabase.com:6543/postgres`
     (remplacer `postgresql://` par `postgresql+psycopg://`).

## 2. Envoi des e-mails (Brevo, gratuit jusqu'à 300 e-mails par jour) — environ 5 minutes
1. Créer un compte sur <https://www.brevo.com>, vérifier l'adresse d'expédition.
2. **SMTP & API → SMTP** : noter le serveur (`smtp-relay.brevo.com`) et l'identifiant (`…@smtp-brevo.com`) ; **Generate SMTP key** (variante Standard), clé affichée une seule fois. Ne pas activer la restriction par adresse IP (Render change d'adresse).
   **Port 2525** sur Render gratuit (les ports 25, 465 et 587 y sont bloqués). Une clé expire après 90 jours sans envoi.
   Une adresse Gmail comme expéditeur fonctionne mais risque les spams : authentifier un nom de domaine (DKIM, DMARC) dès qu'il existe.
(Mailjet, Resend ou le serveur de l'organisme conviennent aussi.)

## 3. Render (serveur) — environ 10 minutes
1. Créer un compte sur <https://render.com> avec GitHub et **autoriser l'accès au dépôt privé**
   `AhmedLakhram/aquapulse_v1.0` uniquement (pas « tous les dépôts »).
2. **New → Blueprint** → choisir le dépôt et la branche → Render lit `render.yaml`.
3. Remplir les variables demandées :
   | Variable | Valeur |
   |---|---|
   | `AQUAPULSE_DATABASE_URL` | chaîne `postgresql+psycopg://…:6543/postgres` de l'étape 1 |
   | `AQUAPULSE_SUPABASE_URL` | `https://xxxx.supabase.co` |
   | `AQUAPULSE_SUPABASE_SERVICE_KEY` | clé `service_role` |
   | `AQUAPULSE_ADMIN_EMAIL` | adresse de l'administrateur |
   | `AQUAPULSE_ADMIN_PASSWORD` | mot de passe fort (12 caractères ou plus) |
   | `AQUAPULSE_PUBLIC_URL` | `https://ecoalert-tn.onrender.com` (adresse donnée par Render) |
   | `AQUAPULSE_SMTP_HOST` / `USER` / `PASSWORD` | valeurs Brevo |
   | `AQUAPULSE_SMTP_PORT` | `2525` |
   | `AQUAPULSE_MAIL_FROM` | `EcoAlert TN <adresse-vérifiée@…>` |
4. **Apply**, puis **Manual Deploy**. Au premier démarrage, le serveur crée les tables (Alembic), charge les
   24 gouvernorats et 264 délégations, et crée l'administrateur.
5. Ouvrir `https://…onrender.com/api/health` → `{"status":"ok"}`. Se connecter sur `/login` avec l'admin, puis
   **retirer `AQUAPULSE_ADMIN_PASSWORD`** des variables Render et activer la double authentification (« Sécurité »).

Le serveur refuse de démarrer si un réglage indispensable manque (message dans **Logs** sur Render).
Offre gratuite de Render : le serveur s'endort après 15 minutes sans visite ; la visite suivante attend
environ une minute.

## 4. Application Android
1. Construire l'APK de version pointant vers le serveur en ligne (voir `mobile/README.md`) :
   `flutter build apk --release --dart-define=API_URL=https://ecoalert-tn.onrender.com`
2. Admin → **Bêta Android** : envoyer l'APK (numéro de version), vérifier l'empreinte SHA-256, **Publier**.
3. Les testeurs créent un compte, demandent l'accès sur `/mobile-app` ; l'admin les accepte ; ils téléchargent
   par un lien personnel valable 10 minutes. Sur Android, autoriser l'installation depuis le navigateur.

## Ce qui reste à faire ensuite
- Nom de domaine (ex. `ecoalert.tn`) au lieu de `onrender.com`.
- Sauvegardes : Supabase garde 7 jours sur l'offre gratuite ; à vérifier avant la mise en service réelle.
- GitHub Actions (tests automatiques à chaque envoi), chiffrement de la clé TOTP (phase 8).
