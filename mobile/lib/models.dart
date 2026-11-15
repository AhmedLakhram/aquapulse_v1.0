/// Données reçues de l'API (mêmes champs que le site).
library;

import 'i18n.dart';

class AppUser {
  final int id;
  final String email, name, role;
  AppUser({required this.id, required this.email, required this.name, required this.role});
  factory AppUser.fromJson(Map<String, dynamic> j) =>
      AppUser(id: j['id'] as int, email: j['email'] as String, name: j['name'] as String, role: j['role'] as String);
  bool get isCitizen => role == 'citizen';
}

const openStates = {'reported', 'verifying', 'accepted', 'assigned', 'in_progress'};

class Incident {
  final int id;
  final String net, kind, src, gov, place, level, state, eta, desc;
  final String? delegation;
  final double lat, lng;
  final int users, createdAt;
  final int? etaAt, prob;
  final bool approx;

  Incident({
    required this.id, required this.net, required this.kind, required this.src, required this.gov,
    required this.place, required this.level, required this.state, required this.eta, required this.desc,
    required this.lat, required this.lng, required this.users, required this.createdAt,
    this.delegation, this.etaAt, this.prob, this.approx = false,
  });

  factory Incident.fromJson(Map<String, dynamic> j) => Incident(
        id: j['id'] as int,
        net: j['net'] as String,
        kind: j['kind'] as String,
        src: j['src'] as String,
        gov: j['gov'] as String,
        place: (j['place'] ?? '') as String,
        level: j['level'] as String,
        state: (j['state'] ?? (j['src'] == 'ai' ? 'forecast' : 'reported')) as String,
        eta: (j['eta'] ?? '') as String,
        desc: (j['desc'] ?? '') as String,
        lat: (j['lat'] as num).toDouble(),
        lng: (j['lng'] as num).toDouble(),
        users: (j['users'] ?? 0) as int,
        createdAt: j['t'] as int,
        delegation: j['delegation'] as String?,
        etaAt: j['eta_at'] as int?,
        prob: j['prob'] as int?,
        approx: (j['approx'] ?? false) as bool,
      );

  bool get isOpen => src != 'ai' && openStates.contains(state);
  bool get isForecast => src == 'ai';
  String get stateLabel => tr('st_$state');
  String get srcLabel => tr('src_$src');
  String get levelLabel => tr('level_$level');
  static const _kindKeys = {"Coupure d'électricité": 'type_elec', "Coupure d'eau": 'type_water', "Fuite d'eau": 'type_leak'};

  /// Les trois types de signalement citoyen sont traduits ; un titre libre d'agent reste tel quel.
  String get kindLabel => _kindKeys.containsKey(kind) ? tr(_kindKeys[kind]!) : kind;
}

class AppNotification {
  final int id;
  final int? incidentId;
  final String message;
  final int createdAt;
  final bool read;
  AppNotification({required this.id, this.incidentId, required this.message, required this.createdAt, required this.read});
  factory AppNotification.fromJson(Map<String, dynamic> j) => AppNotification(
        id: j['id'] as int,
        incidentId: j['incident_id'] as int?,
        message: j['message'] as String,
        createdAt: j['created_at'] as int,
        read: j['read'] as bool,
      );
}

/// « il y a 5 min », « il y a 3 h »…
String ago(int ms, [DateTime? now]) {
  final d = (now ?? DateTime.now()).difference(DateTime.fromMillisecondsSinceEpoch(ms));
  if (d.inMinutes < 1) return tr('now');
  if (d.inMinutes < 60) return tr('ago_min', {'n': '${d.inMinutes}'});
  if (d.inHours < 48) return tr('ago_h', {'n': '${d.inHours}'});
  return tr('ago_d', {'n': '${d.inDays}'});
}
