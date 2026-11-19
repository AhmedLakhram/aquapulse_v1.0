# Journal des modifications — AquaPulse TN

## v1.0 — en cours

### 2026-11-19 — Application 1.0.4 : carte de l'agent
- La carte de l'espace agent suivait le filtre de la liste (« À traiter » par défaut) : un agent ne voyait donc pas sur la carte les incidents en cours, alors que le site les montrait. La carte affiche maintenant tous les incidents ouverts du périmètre, avec un choix « En cours » ou « Tous ».
- Tests : application **19/19**, dont une vérification de la carte.

### 2026-11-19 — Application 1.0.3 : toutes les fonctions du site
À la demande d'Ahmed, l'application reprend les fonctions du site.

**Pour tous** (onglet Compte, rubrique « Informations ») :
- **interruptions programmées**, en liste ou sur carte, avec filtres par réseau et par gouvernorat ;
- pages **Électricité & STEG** et **Eau & SONEDE** : chiffres, incidents prioritaires, coupures programmées, incidents par gouvernorat, risque du jour, conseils ;
- **EcoAlert AI** : indice de risque par gouvernorat, facteur par facteur, et météo du jour. Mêmes règles que `ai.js`. Si Open-Meteo ne répond pas, l'application **n'invente pas de météo** (le site affiche une météo « simulée ») : l'indice ne compte alors que les incidents ;
- **Green Impact** et **À propos** (natures d'information, rôles, questions fréquentes, limites, attribution OpenStreetMap).

**Connexion** : « Demande de compte agent » (STEG ou SONEDE, avec matricule).

**Agents** :
- onglet **Carte**, avec les positions exactes du périmètre ;
- **recherche** dans la liste ;
- bouton « + » pour **publier un incident officiel** ou **programmer une interruption** (GPS ou point sur la carte) ;
- **modification de l'incident** : délai annoncé, niveau, description, confirmation d'un signalement citoyen ;
- **mise à jour de l'intervention** : équipe, nouvelle équipe, responsable, travaux, fin prévue ;
- **suppression d'une photo** (appui long) ;
- **double authentification** (activation et désactivation).

**Administrateur** — onglet Admin :
- statistiques ;
- comptes : validation avec choix du périmètre, refus, suspension, réactivation, modification du périmètre, retrait de la double authentification, mot de passe provisoire ;
- journal d'audit ;
- bêta : versions (publier ou retirer), testeurs, retours.

L'envoi d'un fichier APK reste sur le site, depuis un ordinateur.

Tests : application **19/19** (5 nouveaux : indice de risque, météo indisponible, demande de compte agent, validation d'un agent, Green Impact), `flutter analyze` sans remarque. Serveur inchangé.

### 2026-11-19 — Dates en arabe et page des interruptions
- **Dates et heures en arabe** : elles restaient en français sur le site en arabe (interruptions programmées, heure « données en direct », dates des listes). En cause, le test `window.APi18n` : la variable est déclarée avec `const`, donc absente de `window`. Il est remplacé par `typeof APi18n`.
- **Page des interruptions** : « 1 interruption » et le bouton « Carte » sont maintenant traduits.
- **Application** : les boutons de changement d'état de l'espace agent ont un texte blanc, lisible.

### 2026-11-19 — Green Impact : sobriété numérique retirée de la page publique
- À la demande d'Ahmed, la section « Sobriété numérique » est retirée de `/green-impact`, ainsi que les mesures du site de la réponse publique `/api/green`. Elles concernent le poids des pages, les photos et les mesures du serveur.
- Elles restent disponibles pour l'administrateur seulement, sur `/api/admin/green/server`. La compression gzip et la règle de cache restent actives.
- Tests serveur : **168/168 (+1 ignoré : PostGIS)**.

### 2026-11-19 — Phase 7 (Green Impact, anomalies) et espace agent dans l'application
**Green Impact** (page publique `/green-impact`, API `/api/green`) : uniquement des mesures réelles.
- Réseaux : incidents enregistrés, résolus, taux de résolution, durée de réparation (médiane et 90e centile, de la création au passage à « Résolu » dans l'historique), répartition par gouvernorat, évolution par semaine. Prévisions IA et signalements rejetés exclus.
- **Non calculés, et affichés comme tels** : volume d'eau économisé (aucun débit mesuré) et consommation d'électricité (aucun compteur relié).
- Sobriété numérique : poids réel de chaque page (fichiers servis, avant et après compression ; bibliothèques CDN listées à part), taille des photos stockées, et mesures du serveur depuis son démarrage : requêtes, temps de réponse médian, octets envoyés, réponses « 304 », requêtes SQL et leur durée, mémoire. Détail des requêtes SQL les plus lentes : administrateur seulement (`/api/admin/green/server`).
- Optimisations mesurables : **compression gzip** des pages, scripts et réponses JSON (sauf photos et APK, déjà compressés), et `Cache-Control: no-cache` sur le site. Le navigateur revalide au lieu de retélécharger, et ne garde plus un ancien script après une mise à jour (défaut constaté pendant les essais).

**Détection d'anomalies** (`/api/agent/anomalies`, onglet « Anomalies » de l'espace agent du site et de l'application) : quatre règles simples, sans modèle d'apprentissage. Chaque alerte donne ses chiffres :
- hausse inhabituelle par gouvernorat : 7 jours comparés aux 8 semaines précédentes, loi de Poisson, p < 1 %, et au moins 4 semaines d'historique ;
- pannes répétées dans une même délégation ;
- regroupement de signalements à moins de 1 km en 24 h ;
- taux de rejet élevé.

Le réseau et le périmètre de l'agent sont respectés.

**Application Android 1.0.2 — espace agent** : un agent STEG, un agent SONEDE ou l'administrateur qui se connecte arrive sur son espace :
- incidents de son réseau et de son périmètre, avec des filtres (à traiter, en cours, résolus, rejetés) et le temps réel ;
- fiche d'incident avec la position exacte sur la carte ;
- changement d'état, avec note obligatoire pour un rejet, une résolution ou une réouverture ;
- création d'une intervention (équipe, fin prévue) ;
- messages internes ou visibles des citoyens, photos (visibles ou non des citoyens), historique ;
- onglet Anomalies ;
- compte avec matricule et périmètre.

Tests : serveur **168/168 (+1 ignoré : PostGIS)** ; application **14/14**, `flutter analyze` sans remarque. Essais réels dans le navigateur (local) : page Green Impact, onglet Anomalies d'un agent SONEDE.

### 2026-11-19 — Suppression du compte par le citoyen (droit à l'effacement)
- **Site** (carte → « Mes alertes » → « Mon compte ») et **application Android 1.0.1** (onglet Compte) : « Supprimer mon compte », confirmé par le mot de passe. Textes en français et en arabe.
- Serveur : `POST /api/me/delete` (citoyens seulement ; agents et administrateur : par l'administrateur). Effacés : nom, e-mail, mot de passe, sessions, liens, notifications, lien avec les signalements, accès bêta. Conservés **sans lien avec la personne** : incidents, photos (EXIF/GPS déjà retirés), messages et historique signés « Citoyen ». Dans le journal d'audit, l'adresse est remplacée par « compte supprimé #id ». Mauvais mot de passe : refus (400), compté dans le blocage après échecs.
- Tests : serveur **160/160 (+1 ignoré : PostGIS)** ; application **13/13**, `flutter analyze` sans remarque. Essai réel dans le navigateur (local, arabe) : refus puis suppression, retour à l'accueil, connexion impossible ensuite.

### 2026-11-19 — E-mails de production par Brevo
- Le site en ligne envoie ses e-mails par **Brevo** (`smtp-relay.brevo.com`, port 2525, expéditeur vérifié). Envoi réel confirmé par Ahmed.
- Expéditeur provisoire : une adresse Gmail (risque de spams) ; à remplacer par une adresse d'un domaine authentifié (DKIM, DMARC) quand un nom de domaine sera acheté.
- Guide `docs/DEPLOIEMENT.md` mis à jour (port 2525, clé SMTP, pas de restriction IP).
- **Vérification d'adresse e-mail réactivée** en ligne (variable `AQUAPULSE_REQUIRE_EMAIL_VERIFICATION` retirée : active par défaut en production).
- Le **mot de passe provisoire** donné par l'administrateur valide aussi l'adresse e-mail (comme « mot de passe oublié ») : il débloque une personne qui n'a jamais reçu l'e-mail de vérification. Nouveau test.
- Tests serveur : **157/157 (+1 ignoré : PostGIS)**.

### 2026-11-18 — Scénario de démonstration complet : trois défauts trouvés et corrigés
Un scénario réel a été joué dans un vrai navigateur sur une copie locale du site (base vide, comptes et données fictifs) : inscription d'une citoyenne et d'un voisin, demandes de comptes STEG et SONEDE, validation par l'administrateur avec périmètre, deux signalements (électricité à Tunis, fuite d'eau à Ariana) avec GPS et photo, « Moi aussi », traitement par chaque agent dans son domaine (vérification, intervention, message public, photo de preuve, résolution avec compte rendu), notifications et suivi côté citoyenne, journal d'audit. Captures utilisées dans la présentation « EcoAlert TN - Démonstration détaillée ».
- **Suivi après résolution** : une fois son incident résolu (donc retiré de la carte publique), la citoyenne ne pouvait plus ouvrir son suivi ni lire le compte rendu. La carte garde désormais les données de « mes signalements » pour ouvrir leur fiche.
- **« Moi aussi »** : le bouton restait affiché après la confirmation, et l'auteur d'un signalement le voyait sur son propre incident. Il est maintenant remplacé par le suivi.
- **Arabe** : « Nature » et « ≈ … km de rayon » n'étaient pas traduits dans la fiche d'un incident.
- Tests serveur : **156/156 (+1 ignoré : PostGIS)**.

### 2026-11-17 — Première mise en ligne (Render + Supabase) et correction de l'envoi d'APK
- **En ligne** : `https://ecoalert-tn.onrender.com` (Render, branche `phase5/mobile`, base et fichiers Supabase, e-mails par SMTP Gmail en attendant Brevo). `/api/health` et connexion de l'administrateur vérifiés.
- **Envoi d'APK refusé (erreur 500)** : l'APK universel faisait 53,6 Mo et **Supabase gratuit limite les fichiers à 50 Mo**. Les APK sont maintenant construits par type de processeur (`--split-per-abi`) : 18,9 Mo pour `arm64-v8a` (versionCode 2001), signés avec la clé EcoAlert TN.
- Un refus du stockage Supabase (taille, droits, service injoignable) donne maintenant un **message clair** (413 ou 502) au lieu d'une erreur 500 ; le fichier temporaire est toujours effacé. Nouveau test.
- Le serveur accepte les nouvelles clés secrètes Supabase (`sb_secret_…`).
- Tests : **155/155 sur SQLite (+1 ignoré : PostGIS)**.

### 2026-11-16 — Nouveau nom « EcoAlert TN », préparation de la mise en ligne, APK signé
**Nom** : le site, l'application, les e-mails et la double authentification s'appellent maintenant **EcoAlert TN** (choix d'Ahmed). Les identifiants techniques gardent « aquapulse » (variables `AQUAPULSE_*`, dossiers, dépôt GitHub), pour ne rien casser. Traductions arabes mises à jour (le nom reste en lettres latines).

**Application Android** : identifiant définitif **`com.ecoalert.tn`** (changé avant toute distribution). APK de version **signé** avec une clé créée pour le projet (RSA 4096 bits, valable 27 ans), rangée **hors du dépôt** (`C:\Users\ahmed\.ecoalert\`) ; `mobile/android/key.properties` est ignoré par Git. Sans ce fichier, la version n'est jamais signée avec la clé de débogage. Contournement documenté d'un plantage de l'outil « lint » d'Android avec Java 17.

**Mise en ligne (Render + Supabase)** — guide pas à pas `docs/DEPLOIEMENT.md`, fichier `render.yaml`
- Stockage **Supabase** (`AQUAPULSE_STORAGE=supabase`, bucket privé) pour les photos et les APK : le disque de Render est effacé à chaque redémarrage. L'APK est donné par une **URL signée Supabase de 5 minutes**, après vérification du lien EcoAlert.
- Le mode production refuse maintenant de démarrer avec le stockage local ou sans les variables Supabase.
- Base Supabase par son « pooler » : requêtes préparées désactivées (incompatibles avec PgBouncer).
- Derrière le proxy de Render : vraie adresse IP des visiteurs (`--proxy-headers`), indispensable aux limites anti-abus.
- Comptes à créer par Ahmed : Render, Supabase, Brevo (e-mails). Aucune valeur secrète dans Git.

**Page `/mobile-app`** : version publiée et empreinte SHA-256, demande d'accès à la bêta, téléchargement par lien personnel (10 minutes), mode d'installation. **Admin → onglet « Bêta Android »** : envoi de l'APK, publication / retrait, nombre de téléchargements, testeurs (accepter, retirer, ajouter par e-mail), retours des testeurs. 80 nouveaux textes en arabe.

**Vérifications** : nouveau `tests/test_storage_supabase.py` (fausse API Supabase) et nouveaux cas de refus en production. **154/154 sur SQLite (+1 ignoré : PostGIS) et 155/155 sur PostgreSQL** ; `flutter analyze` sans remarque, `flutter test` 12/12. **Circuit complet testé en local avec le vrai APK signé** (53,6 Mo) : envoi par l'admin, empreinte identique, publication, testeur accepté, lien signé, fichier téléchargé identique. Page `/mobile-app` vérifiée dans le navigateur. Pas encore en ligne : en attente des comptes.

### 2026-11-15 — Phase 5 (début) : application Android Flutter
Nouveau dossier `mobile/` (Flutter 3.50, branche `phase5/mobile`), identifiant **`com.aquapulse.tn`**. Même API que le site ; aucune publication sur les magasins d'applications. Mode d'emploi : `mobile/README.md`.

**Écrans (citoyens)**
- Connexion, création de compte (avec vérification d'e-mail), mot de passe oublié, code de double authentification si le serveur le demande.
- Carte nationale (OpenStreetMap, attribution affichée) et liste des incidents en cours, filtrables électricité / eau, les plus graves d'abord ; fiche détaillée (statut, délégation, fin prévue, position approximative).
- Signalement : type, description, position par le **GPS du téléphone** ou en touchant la carte (Tunisie seulement), photo facultative (appareil photo ou galerie) ; message différent si le signalement rejoint un incident proche.
- « Moi aussi, je suis concerné » sur un incident ouvert.
- Mes signalements et notifications (pastille du nombre de non lues), suivi d'un signalement : étapes, messages de l'organisme, photos, envoi d'une information ou d'une photo.
- Mise à jour en direct par le WebSocket (jeton envoyé par message, renvoyé toutes les 5 minutes).
- Français / arabe avec mise en page de droite à gauche ; textes repris du site quand ils existaient (`lib/i18n.dart`, à faire relire).

**Sécurité** : jeton de renouvellement dans le stockage sécurisé Android (Keystore), jeton d'accès en mémoire, renouvellement automatique avec rotation ; sauvegarde Android désactivée ; HTTP non chiffré seulement vers le PC de développement (`network_security_config.xml`) ; position demandée seulement au signalement, jamais en arrière-plan ; aucun secret dans le code.

**Pas encore fait** : notifications push (compte Firebase à créer par l'équipe), espace agent dans l'application, APK de version signé et distribution par les liens de `/api/beta` (phase 6).

**Vérifications** : `flutter analyze` sans remarque ; `flutter test` : **12/12** (sessions et renouvellement, erreurs du serveur et traduction, envoi de photo, lecture des incidents, traductions complètes, écran de connexion en arabe de droite à gauche, double authentification, création de compte). **APK de test construit** (`com.aquapulse.tn`, libellé « AquaPulse TN », permissions : Internet et position). Pas encore essayé sur un téléphone : aucun appareil branché.

### 2026-11-15 — Phase 3, étape 6 : bêta privée Android (serveur)
Aucune publication sur Google Play ni sur l'App Store : l'APK n'est remis qu'aux testeurs acceptés (`app/routers/beta.py`).

**Testeurs** : un compte demande l'accès (`POST /api/beta/request`, avec une note, par ex. le modèle de téléphone) ; l'administrateur accepte, ajoute directement par e-mail ou retire l'accès (`/api/admin/beta/testers`). Journal d'audit à chaque décision.

**Versions** : l'administrateur envoie l'APK signé (`POST /api/admin/beta/releases`, corps brut, 100 Mo au maximum par défaut). Il est écrit en flux sur le disque (jamais entier en mémoire), vérifié (archive ZIP avec `AndroidManifest.xml` et `classes*.dex`), rangé dans le stockage privé et identifié par son **empreinte SHA-256**. Le `versionCode` est unique. Une version n'est visible des testeurs qu'une fois publiée (`PATCH …/releases/{id}`).

**Liens signés courts** : `GET /api/beta/releases/{id}/link` donne au testeur un lien **valable 10 minutes** (`AQUAPULSE_BETA_LINK_TTL`), lié à son compte et à la version, signé HMAC-SHA256 avec une clé dérivée de `AQUAPULSE_SECRET`. Le lien s'ouvre sans connexion dans le navigateur du téléphone. Refusé si la signature, le testeur, la version ou la date sont modifiés, s'il a expiré, si le testeur a été retiré ou la version dépubliée. Chaque téléchargement est compté (adresse IP hachée).

**Public** : `GET /api/beta/latest` donne seulement le numéro et l'empreinte SHA-256 de la dernière version publiée (pour la page `/mobile-app` de la phase 4), jamais le fichier.

**Retours** : les testeurs envoient une note (1 à 5), un message et leur appareil (`POST /api/beta/feedback`) ; l'administrateur les lit et les classe (`/api/admin/beta/feedback`).

**Base** : révision Alembic `0008` (tables `beta_testers`, `app_releases`, `app_downloads`, `app_feedback`).

**Pas encore d'écran** : les pages (inscription à la bêta, `/mobile-app`, gestion des versions dans l'administration) seront faites avec le nouveau site React de la phase 4 ; aucun texte visible n'a été ajouté à cette étape.

**Vérifications** : nouveau `tests/test_beta.py` (7 cas, avec une archive de test ayant la structure d'un APK). **150/150 sur SQLite (+1 ignoré : PostGIS) et 151/151 sur PostgreSQL.**

### 2026-11-15 — Phase 3, étape 5 : limites administratives réelles (geoBoundaries) et PostGIS
**Données** (`backend/app/data/boundaries/`, choix de la source : geoBoundaries)
- **24 gouvernorats et 264 délégations** de geoBoundaries (gbOpen TUN ADM1/ADM2, géométries simplifiées), d'après **OpenStreetMap (Wambacher), licence ODbL 1.0**, état 2017. Source, licence, attribution et traitements dans `SOURCE.md` ; script reproductible `scripts/build_boundaries.py`.
- Traitements : « El Kef » → « Le Kef » ; noms des délégations gardés tels quels (en arabe pour la plupart) ; rattachement de chaque délégation au gouvernorat qui contient le plus de ses sommets (la source ne le donne pas) ; résultat cohérent (Tunis 21, Sfax 16, Nabeul 16, Sousse 16… 264 au total).
- Les 24 points de référence des gouvernorats de l'application tombent chacun dans le bon polygone (testé).

**Base** : révision Alembic `0007`
- Table `admin_areas` (niveau, nom, gouvernorat, rectangle englobant, GeoJSON), remplie au démarrage si vide ; colonne `incidents.delegation`.
- **Sous PostgreSQL** : `admin_areas.geom` (`geography(MultiPolygon)`) et `incidents.geog` (`geography(Point)`) **calculées par la base** à partir du GeoJSON et de lat/lng (`GENERATED … STORED`), avec **index GiST**. Sous SQLite, le même calcul est fait en Python sur les mêmes polygones (résultats identiques, testé).

**Utilisation**
- `GET /api/locate?lat=&lng=` : gouvernorat et délégation d'un point (`ST_Covers` sous PostGIS). Hors de tout polygone (en mer) : gouvernorat le plus proche, signalé par `exact: false`.
- `GET /api/boundaries?level=1|2&gov=` : contours GeoJSON avec la source et la licence (pour la carte de la phase 4).
- Signalement citoyen : gouvernorat et délégation calculés à partir des **vrais contours** (avant : point de référence le plus proche). Regroupement des signalements proches par **`ST_DWithin`** sur l'index GiST sous PostgreSQL.
- Publication par un agent : refusée si la position est dans un autre gouvernorat que celui déclaré (sinon un agent pourrait publier hors de son périmètre).
- Les incidents existants reçoivent leur délégation, calculée depuis leur position (pas les prévisions IA).
- Site : délégation affichée dans l'espace agent et sur la carte ; page « À propos » : attribution OpenStreetMap / geoBoundaries (obligatoire avec l'ODbL) et liste des limites mise à jour (photos et vérification d'e-mail existent maintenant).
- Arabe : 7 nouveaux textes et 1 phrase variable.

**Vérifications** : nouveau `tests/test_boundaries.py` (9 cas, dont 1 sous PostgreSQL seulement). **143/143 sur SQLite (+1 ignoré : PostGIS) et 144/144 sur PostgreSQL.** Base PostgreSQL locale (données migrées de la v0.3) passée de la révision 0001 à 0007 : mêmes nombres de lignes, 16 incidents sur 16 avec leur délégation, 288 zones.

### 2026-11-15 — Phase 3, étape 4 : temps réel authentifié et filtré, limiteur partagé
**WebSocket `/ws`** (`app/realtime.py`)
- Authentification par **message** `{"type":"auth","token":…}` : le jeton ne passe jamais dans l'URL (qui finit dans les journaux). Jeton invalide, expiré ou compte suspendu : la connexion reste « anonyme ». Le site renvoie le jeton toutes les 5 minutes et le renouvelle s'il a expiré.
- Abonnement `{"type":"subscribe","nets":[…],"govs":[…]}` : réseaux et gouvernorats voulus (valeurs inconnues ignorées). L'espace agent ne reçoit que son réseau.
- Les événements ne contiennent que `{type, id, net, gov}` : **jamais de position ni de texte** ; le client recharge par l'API, qui applique ses propres droits.
- Destinataires : public (nouveaux incidents, changements visibles sur la carte) ; **agents** du bon réseau et du bon périmètre seulement (nouveau commentaire, nouvelle photo) ; **compte précis** (nouvelle notification d'un citoyen, envoyée seulement après validation de la transaction).
- Origine vérifiée pour les navigateurs (le site lui-même ou une origine CORS déclarée) ; 4 Ko au plus par message ; 5 000 connexions au plus.

**Limiteur de débit partagé** (`app/ratelimit.py`, table `rate_hits`)
- Les compteurs (connexion, échecs de mot de passe, inscriptions, e-mails, signalements, photos, renouvellements) sont **en base** : identiques pour toutes les instances de l'API et conservés après un redémarrage (le verrouillage après 5 mots de passe faux ne s'efface plus en relançant le serveur).
- Fenêtre glissante exacte ; adresses IP et e-mails **hachés** (SHA-256) dans la table ; anciennes lignes effacées au fil de l'eau. Si la base est injoignable, retour temporaire à un compteur en mémoire (journalisé). `AQUAPULSE_RATE_LIMIT=memory` pour un seul processus.

**Base** : révision Alembic `0006` (table `rate_hits`).

**Site** : `common.js` (authentification et abonnement du WebSocket) ; espace agent (commentaires et photos rafraîchis en direct) ; carte (notification personnelle en direct).

**Vérifications** : nouveau `tests/test_realtime_ratelimit.py` (11 cas). **135/135 sur SQLite et 135/135 sur PostgreSQL.** Vérifié dans le navigateur : l'agent connecté reçoit le commentaire d'un citoyen et la liste se met à jour seule. Les tests durent plus longtemps (environ 75 s au lieu de 45 s) car chaque limite est maintenant une écriture en base.

### 2026-11-15 — Phase 3, étape 3 : photos et pièces jointes
**Nettoyage des photos** (`app/media.py`, nouvelle dépendance **Pillow**)
- Chaque photo est décodée puis **réencodée en WebP** : rien n'est recopié des métadonnées (EXIF dont la **position GPS**, modèle du téléphone, XMP, profils). Vérifié par un test sur une vraie photo JPEG contenant des coordonnées GPS.
- Le type est vérifié **sur le contenu** et non sur le nom : JPEG, PNG ou WebP seulement ; un PNG annoncé comme JPEG, un PDF ou un script sont refusés. 8 Mo au maximum (lecture arrêtée dès le dépassement), 40 millions de pixels au maximum (protection contre les « bombes de décompression »).
- L'orientation du téléphone est appliquée aux pixels, et l'image est réduite à 2560 px au plus (Green IT).

**Stockage privé** (`app/storage.py`)
- Les fichiers sont rangés hors du site (`backend/uploads/`, hors de Git, réglable par `AQUAPULSE_UPLOAD_DIR`) sous un nom aléatoire choisi par le serveur. Ils ne sont **jamais servis comme fichiers statiques** : `GET /api/attachments/{id}/file` vérifie la session et les droits à chaque lecture.
- Interface prête pour un bucket privé Supabase Storage (phase 8, `AQUAPULSE_STORAGE`).

**Droits** (`/api/incidents/{id}/attachments`)
- Citoyen ayant signalé ou confirmé l'incident : peut joindre jusqu'à 5 photos tant que l'incident est ouvert ; ses photos ne sont **vues que par les agents** (jamais par les autres citoyens).
- Agents habilités : voient toutes les photos de l'incident, ajoutent des photos internes ou visibles des citoyens concernés (preuve de réparation), et peuvent supprimer une photo (modération). 20 photos au maximum par incident, 30 envois par heure et par compte.
- Chaque ajout et suppression va dans l'historique de l'incident et au journal d'audit.

**Base** : révision Alembic `0005` (table `attachments` : clé de stockage, type, taille, dimensions, empreinte SHA-256, visibilité, légende).

**Site**
- Espace agent : bloc « Photos » (vignettes, ajout avec légende et visibilité, suppression).
- Carte : photo facultative dans le formulaire de signalement ; photos et ajout de photo dans « Suivi de mon signalement ».
- `common.js` : envoi d'un fichier brut et affichage des photos protégées (chargées avec la session).
- Arabe : 30 nouveaux textes et 3 phrases variables dans `i18n-ar.js`.

**Vérifications** : nouveau `tests/test_attachments.py` (8 cas). **124/124 sur SQLite et 124/124 sur PostgreSQL.** Envoi et affichage d'une photo vérifiés dans le navigateur.

### 2026-11-15 — Phase 3, étape 2 : équipes, interventions, commentaires
**Équipes** (`/api/teams`) : chaque équipe appartient à un organisme (STEG ou SONEDE), éventuellement à un gouvernorat. Les agents créent et désactivent les équipes de leur organisme (dans leur périmètre) ; l'administrateur choisit l'organisme. Nom unique par organisme, sans tenir compte des majuscules ni des accents. `GET /api/agent/colleagues` liste les agents actifs du même organisme (sans leur e-mail), pour choisir le responsable.

**Interventions** (`/api/incidents/{id}/interventions`, `PATCH /api/interventions/{id}`)
- Équipe, agent responsable, travaux prévus, **date prévue de fin (vraie date)**, début et fin réels, compte rendu. Une seule intervention ouverte par incident ; l'équipe et le responsable doivent être du bon organisme.
- Liée au cycle de vie : créer l'intervention d'un incident « Accepté » le passe à **« Assigné »** (impossible d'assigner sans intervention) ; « En cours » note l'heure de début ; « Résolu » clôt l'intervention avec le **compte rendu** (la note obligatoire) ; revenir à « Accepté » ou rejeter l'annule ; revenir de « En cours » à « Assigné » la remet en « Prévue ».
- Un agent ne publie plus directement un incident « Assigné » (choix : Accepté ou En cours).
- Chaque création et modification va dans l'historique (équipe et responsable par leur nom, avant / après) et au journal d'audit. Les citoyens concernés sont prévenus de l'assignation et de la date de fin prévue.
- Nouvelle colonne `incidents.eta_at` : la date prévue est visible sur la carte publique (« Fin prévue »), à côté du délai en texte libre de la v0.3.

**Commentaires** (`/api/incidents/{id}/comments`)
- Agents : commentaire interne (par défaut) ou visible des citoyens qui ont signalé l'incident ; un message public les notifie.
- Citoyen ayant signalé l'incident : voit les messages publics, signés « STEG » / « SONEDE » (jamais le nom de l'agent), et peut ajouter une information tant que l'incident est ouvert. Ses messages ne sont jamais internes et sont signés « Citoyen ». Les autres citoyens n'y ont pas accès.

**Base** : révision Alembic `0004` (tables `teams`, `interventions`, `comments` ; colonne `incidents.eta_at`).

**Site**
- Espace agent : bloc « Intervention » (création, mise à jour, ajout d'équipe, interventions passées avec compte rendu) et bloc « Commentaires » (interne ou visible des citoyens). Les noms d'équipes et d'agents ne sont pas « traduits ».
- Carte : pour ses propres signalements, le citoyen voit « Suivi de mon signalement » (étapes, messages de l'organisme) et peut envoyer une information.
- Arabe : 51 nouveaux textes dans `i18n-ar.js`.

**Corrigé au passage** : `lower()` de SQLite ignore les lettres accentuées (« Équipe » ≠ « équipe ») ; la comparaison des noms d'équipes se fait en Python.

**Vérifications** : nouveau `tests/test_operations.py` (7 cas). **116/116 sur SQLite et 116/116 sur PostgreSQL.** Parcours vérifié dans le navigateur en arabe (agent : acceptation, équipe, intervention, commentaire public ; citoyen : suivi et réponse).

### 2026-11-15 — Phase 3, étape 1 : cycle de vie des incidents et historique
**États contrôlés** (`app/workflow.py`)
- Le statut libre est remplacé par un état codé : `reported` (Signalé) → `verifying` (En vérification) → `accepted` (Accepté) → `assigned` (Assigné) → `in_progress` (En cours d'intervention) → `resolved` (Résolu), plus `rejected` (Rejeté : doublon, faux signalement). Les prévisions IA ont l'état `forecast` et ne changent jamais d'état.
- Transitions permises par rôle : agents STEG/SONEDE dans leur réseau et leur périmètre, administrateur partout. Rouvrir un signalement rejeté : administrateur uniquement.
- Note obligatoire : motif d'un rejet, compte rendu d'une résolution, raison d'une réouverture.
- Nouvelle route `POST /api/incidents/{id}/transition` ; `PATCH` ne change plus que délai, niveau, source et description. Un agent qui publie un incident choisit l'état de départ (Accepté, Assigné ou En cours).
- La liste des agents indique pour chaque incident les étapes possibles (`next`).

**Historique** (table `incident_events`)
- Chaque création, changement d'état, modification (avant / après, seulement si la valeur change) et confirmation citoyenne est enregistrée avec la date, l'auteur et la note.
- `GET /api/incidents/{id}/history` : complet pour les agents habilités et l'administrateur ; pour le citoyen qui a signalé l'incident, seulement les changements d'état, sans l'identité des agents. Le nom des citoyens n'est jamais recopié dans l'historique (« Citoyen »).
- Les citoyens qui ont signalé l'incident reçoivent une notification à chaque changement d'état (avec le motif ou le compte rendu à la clôture). Chaque transition est aussi au journal d'audit.

**Doublons** : `POST /api/incidents/{id}/confirm` (« Moi aussi, je suis concerné » sur la carte) permet à un citoyen de confirmer un incident existant au lieu d'en créer un autre ; une seule confirmation par compte, position non envoyée. Un nouveau signalement ne fusionne plus avec un incident rejeté ou résolu.

**Public** : les signalements rejetés ne sont jamais publiés, même avec `include_resolved`.

**Base** : révision Alembic `0003` (colonne `incidents.state`, index, table `incident_events`). Les 8 anciens libellés de la v0.3 reçoivent leur état (« En attente de vérification » → Signalé, « En cours d'analyse » → En vérification, « Planifié » → Accepté, « Équipe en route » → Assigné…). Un libellé inconnu devient « En cours » pour un incident officiel, « Signalé » pour un signalement citoyen. **Le libellé d'origine est conservé** dans `status`, et **aucun événement d'historique n'est inventé** pour les incidents anciens (vérifié sur une copie de `aquapulse_v2.db`).

**Site**
- Espace agent : étiquette d'état colorée, boutons des seules étapes permises, champ de note, historique chronologique, filtre « Rejetés ». Le formulaire de publication propose l'état de départ.
- Carte : bouton « Moi aussi, je suis concerné » pour les citoyens connectés.
- Arabe : 41 nouveaux textes et 2 phrases variables dans `i18n-ar.js`. Corrigé au passage : les filtres de l'espace agent (« À traiter (2) ») ne se traduisaient pas.

**Vérifications** : nouveau `tests/test_workflow.py` (11 cas) ; anciens tests adaptés à la nouvelle API. **109/109 sur SQLite et 109/109 sur PostgreSQL.** Parcours vérifié dans le navigateur en arabe (agent : vérification → acceptation, rejet sans motif refusé ; citoyen : « Moi aussi »).

### 2026-11-15 — Phase 2, étape 5 : authentification renforcée
**Sessions**
- Jeton d'accès : **JWT HS256 de 15 minutes** (PyJWT), signé par `AQUAPULSE_SECRET` ; algorithme `none`, autre clé, autre type de jeton et jeton expiré refusés. Rôle et statut toujours relus en base.
- **Jeton de renouvellement** (30 jours) : cookie `HttpOnly` limité à `/api/auth` pour le site (invisible pour JavaScript) ; dans la réponse pour l'application mobile (`"client": "mobile"`). Seule son empreinte SHA-256 est stockée.
- **Rotation** à chaque renouvellement ; un ancien jeton rejoué (vol probable) **coupe toute la session**. Déconnexion, suspension par l'admin et changement de mot de passe ferment les sessions.
- Site : `common.js` renouvelle le jeton tout seul quand il expire (un seul appel à la fois) ; « Déconnexion » prévient le serveur.
- CORS : `allow_credentials` activé pour le cookie (origines toujours listées une par une).

**Mots de passe**
- **Argon2id** (`argon2-cffi`) pour les nouveaux mots de passe. Les anciens hachages PBKDF2 de la v0.3 restent valides et sont **remplacés par Argon2 à la connexion suivante**, sans rien demander à l'utilisateur.
- **Mot de passe oublié** : lien à usage unique valable 1 heure (`/login?reset=…`), réponse identique que l'adresse existe ou non, toutes les sessions fermées après le changement.

**Vérification de l'adresse e-mail**
- Lien à usage unique valable 48 heures envoyé à l'inscription (citoyens et agents) ; « Renvoyer l'e-mail de vérification » sur la page de connexion (même réponse que le compte existe ou non).
- Connexion refusée tant que l'adresse n'est pas vérifiée **en staging/production** (`AQUAPULSE_REQUIRE_EMAIL_VERIFICATION`, désactivé par défaut en local pour ne pas gêner le développement).
- Les comptes existants avant cette version (base migrée, admin, comptes de démo) sont considérés comme vérifiés.
- Les jetons des liens sont retirés de la barre d'adresse dès l'ouverture de la page.

**Double authentification (TOTP, agents et administrateur)**
- Bouton « Sécurité » dans l'espace agent et l'administration (`assets/mfa.js`) : clé à saisir dans Google Authenticator, Microsoft Authenticator, FreeOTP… (ou lien `otpauth://` sur le téléphone), confirmation par un code.
- Ensuite, connexion = mot de passe **+ code à 6 chiffres** ; un mauvais code compte comme un échec (verrouillage après 5). Désactivation : mot de passe + code.
- Téléphone perdu : l'admin retire la double authentification d'un agent (bouton dans « Utilisateurs », journalisé) ; pour l'admin lui-même : `python -m app.manage disable-mfa <e-mail>`.
- Limite connue : la clé TOTP est stockée en clair en base (jamais renvoyée par l'API). Son chiffrement est prévu avec la gestion des secrets de la phase 8.

**E-mails** (`app/mailer.py`)
- `AQUAPULSE_MAIL_BACKEND=console` en local (e-mail affiché dans le terminal) ; `smtp` obligatoire en staging/production (Brevo, Resend, Mailjet ou serveur de l'organisme — à choisir). Textes en français et en arabe.

**Production** : l'API refuse aussi de démarrer sans envoi d'e-mails configuré, sans `AQUAPULSE_PUBLIC_URL` en HTTPS, ou avec un cookie `SameSite=None` non `Secure`. Variables documentées dans `backend/.env.example`.

**Base** : révision Alembic `0002` (colonnes `email_verified`, `mfa_secret`, `mfa_enabled` ; tables `refresh_tokens`, `auth_tokens`).
- Problème évité grâce au test sur la copie de `aquapulse_v2.db` : sous SQLite, le mode « batch » d'Alembic recréait la table `users`, et la cascade des clés étrangères **effaçait les signalements**. La migration utilise maintenant des `ALTER TABLE ADD COLUMN` simples, et le mode batch est désactivé.

**Arabe** : 57 nouveaux textes ajoutés à `i18n-ar.js` (connexion, mot de passe oublié, double authentification, messages du serveur, journal d'audit). Vérifié à l'écran en arabe. **À faire relire par un arabophone.**

**Vérifications**
- Tests : nouveau `tests/test_auth_v2.py` (25 cas). **98/98 sur SQLite et 98/98 sur PostgreSQL.**
- Essai réel dans le navigateur (base locale jetable) :
  - activation de la double authentification par un agent, puis connexion avec code ;
  - renouvellement automatique d'un jeton expiré ;
  - mot de passe oublié jusqu'au nouveau mot de passe (l'ancien est refusé) ;
  - affichage en arabe.
- Deux défauts trouvés pendant l'essai et corrigés :
  - l'e-mail en mode console plantait sur la console Windows à cause de l'arabe (test ajouté) ;
  - le bouton « Fermer » était invisible.

### 2026-11-15 — Phase 2, étape 4 : migration SQLite → PostgreSQL
- `app/sqlite_to_postgres.py` : `python -m app.sqlite_to_postgres --target <URL> [--dry-run] [--skip-demo]` (URL aussi lue dans `AQUAPULSE_DATABASE_URL`, mot de passe jamais affiché).
  - Source ouverte en **lecture seule** (`mode=ro`) ; structure v0.3 vérifiée avant toute lecture.
  - Cible obligatoirement **neuve** ; sinon arrêt sans rien écrire (code retour 1).
  - **Une seule transaction** : schéma Alembic 0001 → copie (identifiants conservés) → remise à niveau des séquences PostgreSQL → comparaison des comptes de lignes **et** des identifiants table par table → dernière révision. Au moindre écart, tout est annulé.
  - `--dry-run` : tout est fait puis annulé. `--skip-demo` : laisse de côté les 18 incidents et 4 coupures du jeu de démonstration et les comptes `@demo.tn`, avec ce qui en dépend (signalements, notifications) ; prévient si de vrais signalements étaient regroupés sur un incident de démonstration.
- Exécuté sur `aquapulse_v2.db` → base locale `aquapulse` (Docker) : users 3/3, incidents 19/19, reporters 1/1, notifications 0/0, scheduled 4/4, audit 3/3. Simulation `--skip-demo` : 1 incident et 0 coupure programmée gardés (18 + 4 de démonstration écartés). Un second lancement est bien refusé.
- Empreinte SHA-256 de `aquapulse_v2.db` identique avant et après.
- L'API démarre sur PostgreSQL avec ces données (`/api/health` ok, 18 incidents publics dont 5 à position floutée, pages servies).
- Tests : `tests/test_sqlite_to_postgres.py` (7 cas : copie complète, `--skip-demo`, simulation, cible non neuve, source étrangère, lecture seule, copie de la vraie base). **68/68 sur SQLite et 68/68 sur PostgreSQL.**

### 2026-11-15 — Phase 2, étape 3 : PostgreSQL + PostGIS en local (Docker)
- `infra/docker-compose.yml` : PostgreSQL 17 + PostGIS 3.5 (`postgis/postgis:17-3.5`), port 5433 ouvert seulement sur la machine (127.0.0.1), données dans un volume Docker. Bases `aquapulse` (développement) et `aquapulse_test` (tests), PostGIS activé dans les deux (`infra/postgres/init.sql`).
- Mot de passe dans `infra/.env` (non versionné ; modèle : `infra/.env.example`).
- Le backend utilise PostgreSQL si `AQUAPULSE_DATABASE_URL` est défini, sinon SQLite comme avant (`backend/.env.example` mis à jour).
- Tests sur PostgreSQL : `cd backend` puis `.\scripts\test-postgres.ps1`. Les tests refusent toute base dont le nom ne finit pas par `_test` (ses tables sont vidées à chaque lancement).
- Vérifié : **61/61 réussis sur SQLite et 61/61 sur PostgreSQL** (horodatages en `bigint`, coordonnées en `double precision`, révision Alembic `0001`).
- `backend/pytest.ini` : dossier temporaire des tests dans `backend/.pytest_tmp` (règle le refus d'accès vu sur ce PC).

### 2026-11-15 — Phase 2, étape 2 : SQLAlchemy 2 + Alembic (mêmes tables)
- `app/models.py` : les 6 tables de la v0.3 décrites avec SQLAlchemy (mêmes noms, colonnes, CHECK, index, index partiel sur le matricule). Horodatages en `BIGINT` et coordonnées en `DOUBLE PRECISION` sous PostgreSQL ; types inchangés sous SQLite.
- `migrations/` (Alembic) : révision `0001` = schéma v0.3 à l'identique. `alembic upgrade head` depuis `backend/` ; l'URL vient de `AQUAPULSE_DATABASE_URL` (PostgreSQL) ou `AQUAPULSE_DB` (SQLite), jamais d'un fichier versionné.
- `app/db.py` : connexion par SQLAlchemy (SQLite ou PostgreSQL). Les requêtes restent en SQL commun aux deux bases ; les `INSERT` utilisent `RETURNING id`. Elles passeront en SQLAlchemy Core/ORM au fil de la phase 3 (refonte métier).
- Au démarrage : une base créée par la v0.3 (sans table `alembic_version`) est reconnue, marquée `0001` sans être modifiée, puis mise à jour. Une base étrangère ou partielle est toujours refusée sans y écrire (le mode WAL n'est activé qu'après cette vérification).
- Tests : nouveau `tests/test_migrations.py` (5 cas) — le schéma Alembic est comparé colonne par colonne, index par index et clé par clé au schéma SQL exact de la v0.3 (`tests/legacy_schema.py`) ; `models.py` et les migrations ne divergent pas ; une **copie** de `aquapulse_v2.db` passe à la dernière révision sans perte de lignes. **61/61 réussis.**
- Seule différence admise : les clés primaires portent un `NOT NULL` explicite (déjà implicite pour une clé primaire).

### 2026-11-15 — Phase 2, étape 1 : dépôt Git
- Dépôt Git créé dans `aquapulse_v1.0` (branche `main`). Pas encore de dépôt GitHub : il sera créé quand le compte sera prêt.
- `.gitignore` complété. Exclus : bases (`*.db`, `*.sqlite*`, dumps), `.env` et ses variantes (`.env.example` reste suivi), clés et certificats (`*.pem`, `*.key`, `*.p12`), keystores Android (`*.jks`, `*.keystore`, `key.properties`), fichiers Firebase, `node_modules/`, `dist/`, `build/`, fichiers d'éditeurs.
- Vérifié avant le premier commit : `backend/aquapulse_v2.db` et `backend/.venv` sont ignorés, et aucun secret n'est écrit en dur dans le code (les comptes de démonstration et l'admin reçoivent un mot de passe aléatoire ou lu dans l'environnement).
- Tests : 56/56 réussis. Remarque : sur ce PC, pytest n'a pas le droit d'écrire dans `AppData\Local\Temp\pytest-of-ahmed` (3 erreurs « Access is denied », sans rapport avec le code). En cas d'erreur, supprimer ce dossier ou lancer `python -m pytest --basetemp=.pytest_tmp`.

### 2026-11-15 — Arabe, logo, préparation Claude Code
**Site bilingue français / arabe**
- `assets/i18n.js` : moteur de langue chargé sur les 10 pages. Bouton « العربية / Français » dans la barre du haut (en bas de l'écran sur connexion, agent, admin). Choix mémorisé ; lien direct `?lang=ar`.
- Arabe : page entière en droite-à-gauche (`dir="rtl"`), dates au format `ar-TN`, carte et champs e-mail/mot de passe/coordonnées gardés de gauche à droite.
- `assets/i18n-ar.js` : dictionnaire (≈ 430 textes : pages, menus, messages, statuts, gouvernorats, erreurs du serveur). Téléchargé seulement si l'arabe est choisi.
- Les textes ajoutés dynamiquement (listes, fenêtres de la carte, messages) sont traduits aussi.
- Protection : les listes déroulantes sans `value` gardent leur valeur française, donc le serveur reçoit toujours le statut ou le gouvernorat attendu.
- CSS : corrections RTL (bordures, tableaux, menu mobile, flèches, bandeau des partenaires).
- Vérifié dans Chrome (accueil et connexion en arabe, sans erreur JavaScript). La carte n'a pas pu être affichée dans l'environnement de test (pas d'accès à cdnjs pour Leaflet), même chose en français.
- **À faire relire par un arabophone** avant mise en production.

**Logo**
- Nouveau logo : drapeau tunisien dessiné selon la loi organique 99-56 (disque L/3, croissant L/4 et L/5, étoile décalée de L/30). En-tête, pied de page, connexion, agent, admin, icône d'onglet (`img/logo-tn.svg`).
- Icônes pour l'application mobile : `img/app-icon-192.png`, `img/app-icon-512.png`.

**Partenaires**
- Les logos des autres partenaires n'ont pas été ajoutés (accord écrit nécessaire, §12). Le code est prêt : déposer le fichier dans `img/partenaires/` (voir `LISEZMOI.md`) ; sinon le sigle coloré reste affiché.

**Claude Code**
- `CLAUDE.md` (contexte et règles lus automatiquement), `docs/PROMPT_CLAUDE_CODE.md` (installation et prompts par phase), `docs/CAHIER_DES_CHARGES.md`.

### 2026-11-15 — Phase 2 (début) : corrections de sécurité urgentes
**Vie privée — positions GPS**
- Les positions des signalements citoyens sont floutées sur une grille de 0,005° (≈ 500 m) dans toutes les réponses publiques : `GET /api/incidents`, la réponse de `POST /api/reports` (un incident regroupé portait la position d'un autre citoyen) et `GET /api/me/reports`.
- Le floutage reste actif après confirmation par un agent (un incident est « d'origine citoyenne » dès qu'il a des signalants).
- Les agents (`GET /api/agent/incidents`) voient toujours la position exacte. Les incidents officiels ne sont pas floutés.
- Nouveau champ `approx` (true/false) ; la carte affiche « Position approximative ».

**Configuration par environnement** (`app/settings.py`, `backend/.env.example`)
- `AQUAPULSE_ENV` = local | test | staging | production. En staging/production l'API refuse de démarrer si : clé `AQUAPULSE_SECRET` absente ou < 32 caractères, données de démo actives, comptes de démo demandés, CORS `*` ou non HTTPS.
- Données de démonstration désactivées par défaut hors local (avant : actives par défaut partout).
- En production, le mot de passe admin n'est plus généré ni affiché dans les logs : `AQUAPULSE_ADMIN_PASSWORD` est exigé au premier démarrage.
- CORS : origines listées dans `AQUAPULSE_CORS_ORIGINS` (nécessaire pour Cloudflare Pages → Render).
- Le mode local fonctionne comme en v0.3.

**Images (Green IT)**
- Photos et logos convertis en WebP : 279 Ko → 104 Ko (−63 %). Les originaux JPG/PNG restent dans `assets/img`.

**Tests**
- Résultat sur le PC (avant correction) : 52 réussis, 4 échecs, tous dans `test_auth_matricule.py`. Ce fichier, identique à celui de la v0.3, testait une ancienne API (connexion par `username`, route `/api/admin/pending-agents`). Il a été réécrit pour l'API actuelle, avec les mêmes règles vérifiées (mot de passe propre à chaque compte, inscription citoyen immédiate, matricule obligatoire, validation admin, STEG interdit sur le réseau eau).
- Nouveau fichier `tests/test_privacy_config.py` (14 cas) : **14/14 réussis** sur le PC.
- Après correction : **56/56 tests réussis** sur le PC.

### 2026-11-15 — Phase 1 : copie et audit
- Création du dossier `aquapulse_v1.0`, copie de `aquapulse_v0.3` (52 fichiers). Le dossier `aquapulse_v0.3` n'est pas modifié.
- Non copiés : `backend/.venv` et les `__pycache__` (à recréer : `python -m venv .venv` puis `pip install -r requirements.txt`).
- Ajout de `docs/AUDIT_ET_PLAN.md` : état réel de la v0.3, problèmes de sécurité et de données, plan de migration par phases.
- Aucune modification du code pour l'instant. Tests non relancés pendant l'audit (à faire sur le PC : `cd backend && python -m pytest`).
