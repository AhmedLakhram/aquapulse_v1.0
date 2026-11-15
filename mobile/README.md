# AquaPulse TN — application Android (Flutter)

Application citoyenne : carte et liste des coupures, signalement avec GPS et photo, « Moi aussi »,
suivi de ses signalements, notifications dans l'application, français / arabe (droite à gauche).
Même API que le site (`backend/`). **Bêta privée : aucune publication sur Google Play ni l'App Store.**

Identifiant Android : `com.aquapulse.tn` (définitif une fois distribué).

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
- APK de version signé (keystore hors de Git) et distribution par les liens signés de `/api/beta` : phase 6.
