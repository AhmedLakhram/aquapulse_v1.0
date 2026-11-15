/// Réglages de l'application, fixés à la compilation (aucun secret ici).
///
/// Adresse de l'API : `--dart-define=API_URL=https://api.exemple.tn`
/// Par défaut : http://127.0.0.1:8000, utilisable sur un téléphone branché en USB grâce à
/// `adb reverse tcp:8000 tcp:8000` (le téléphone joint alors le serveur du PC).
/// Le HTTP non chiffré n'est autorisé que vers 127.0.0.1 / localhost / 10.0.2.2
/// (android/app/src/main/res/xml/network_security_config.xml) ; partout ailleurs, HTTPS obligatoire.
class Config {
  static const apiUrl = String.fromEnvironment('API_URL', defaultValue: 'http://127.0.0.1:8000');

  static String get wsUrl {
    final u = Uri.parse(apiUrl);
    return u.replace(scheme: u.scheme == 'https' ? 'wss' : 'ws', path: '/ws').toString();
  }

  /// Tuiles OpenStreetMap (même fond que le site). Attribution obligatoire, affichée sur la carte.
  static const tileUrl = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
  static const userAgent = 'com.aquapulse.tn';
}
