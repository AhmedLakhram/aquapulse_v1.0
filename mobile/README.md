# EcoAlert TN — application Android (Flutter)

Application citoyenne : carte et liste des coupures, signalement avec GPS et photo, « Moi aussi »,
suivi de ses signalements, notifications dans l'application, français / arabe (droite à gauche).
Même API que le site (`backend/`). **Bêta privée : aucune publication sur Google Play ni l'App Store.**

Identifiant Android : `com.ecoalert.tn` (définitif une fois distribué).

## Essayer sur un téléphone branché en USB
1. Sur le téléphone : *Paramètres → À propos → appuyer 7 fois sur « Numéro de build »*, puis
   *Options pour les développeurs → Débogage USB* ; brancher le câble et accepter l'empreinte du PC.
2. Démarrer le serveur sur le PC (voir `backend/`) : `uvicorn app.main:app --reload`.
3. Dans un autre PowerShell :
   ```powershell
   cd mobile
   adb devices                      # le téléphone doit apparaître avec « device »
   adb reverse tcp:8000 tcp:8000    # le téléphone joint le serveur du PC par le câble
   flutter run
   ```

## Commandes utiles
```powershell
flutter test                       # tests (API, sessions, traductions, écrans)
flutter analyze
flutter build apk --debug          # APK de test : build/app/outputs/flutter-apk/app-debug.apk
flutter run --dart-define=API_URL=https://api.exemple.tn   # autre serveur (HTTPS obligatoire hors du PC)
```

## APK de version signé (distribution aux testeurs)
- Clé de signature : `C:\Users\ahmed\.ecoalert\ecoalert-release.jks` (hors du dépôt), mots de passe dans
  `mobile/android/key.properties` (ignoré par Git ; copie dans `C:\Users\ahmed\.ecoalert\key.properties.sauvegarde`).
  **Sauvegarder ces deux fichiers ailleurs (clé USB, coffre de mots de passe)** : sans eux, impossible de
  publier une mise à jour que les téléphones accepteront.
- Construire pour le serveur en ligne :
  ```powershell
  flutter build apk --release --split-per-abi --dart-define=API_URL=https://ecoalert-tn.onrender.com
  ```
  Ajouter `--split-per-abi` : un APK par type de processeur (≈ 19 Mo au lieu de 54 Mo). **Supabase gratuit refuse
  les fichiers de plus de 50 Mo.** Envoyer `app-arm64-v8a-release.apk` (presque tous les téléphones récents) dans
  **Admin → Bêta Android**, avec le versionCode indiqué par Android (ex. 2001 = 2 × 1000 + 1), puis publier.
- Chaque nouvelle version : augmenter `version:` dans `pubspec.yaml` (ex. `1.0.1+2` : le nombre après `+`
  est le versionCode, qui doit toujours augmenter).

## Sécurité et vie privée
- Jeton d'accès (15 min) en mémoire ; jeton de renouvellement dans le stockage sécurisé Android (Keystore),
  remplacé à chaque renouvellement. Sauvegarde Android désactivée (`allowBackup=false`).
- HTTP non chiffré autorisé seulement vers 127.0.0.1 / localhost / 10.0.2.2 (développement).
- Position demandée seulement au moment du signalement (jamais en arrière-plan). Les positions des autres
  citoyens arrivent floutées (≈ 500 m) par le serveur.
- Photos : réduites par l'application, puis réencodées par le serveur qui supprime toutes les métadonnées (GPS).
- Temps réel : jeton envoyé dans un message du WebSocket, jamais dans l'URL.

## Pas encore fait
- Notifications push (Firebase Cloud Messaging) : nécessite un compte Firebase créé par l'équipe.
- Espace agent STEG / SONEDE dans l'application (reste sur le site).
