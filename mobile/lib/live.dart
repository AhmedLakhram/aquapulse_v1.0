import 'dart:async';
import 'dart:convert';

import 'package:web_socket_channel/web_socket_channel.dart';

import 'api.dart';
import 'config.dart';

/// Temps réel (WebSocket /ws), même protocole que le site :
/// le jeton d'accès est envoyé dans un MESSAGE `auth` (jamais dans l'URL), puis renvoyé toutes les
/// 5 minutes (il expire au bout de 15). Reconnexion automatique après 5 s si la connexion tombe.
class Live {
  Live(this.api, {required this.onEvent});

  final Api api;
  final void Function(Map<String, dynamic> event) onEvent;
  WebSocketChannel? _ch;
  Timer? _auth, _retry;
  bool _stopped = false;
  static const _control = {'hello', 'auth', 'subscribed'};
  /// Désactivé dans les tests d'écrans (pas de vrai serveur WebSocket).
  static bool enabled = true;

  void start() {
    if (!enabled) return;
    _stopped = false;
    _connect();
  }

  void _connect() {
    if (_stopped) return;
    try {
      final ch = WebSocketChannel.connect(Uri.parse(Config.wsUrl));
      _ch = ch;
      ch.stream.listen(_onMessage, onDone: _scheduleRetry, onError: (_) => _scheduleRetry(), cancelOnError: true);
      _sendAuth();
      _auth?.cancel();
      _auth = Timer.periodic(const Duration(minutes: 5), (_) => _sendAuth());
    } catch (_) {
      _scheduleRetry();
    }
  }

  Future<void> _sendAuth() async {
    if (api.accessToken == null) return;
    _ch?.sink.add(jsonEncode({'type': 'auth', 'token': api.accessToken}));
  }

  Future<void> _onMessage(dynamic raw) async {
    Map<String, dynamic> m;
    try {
      m = Map<String, dynamic>.from(jsonDecode(raw as String));
    } catch (_) {
      return;
    }
    if (m['type'] == 'auth' && m['ok'] == false && api.loggedIn) {
      if (await api.refresh()) _sendAuth();     // jeton expiré : renouvelé puis renvoyé
      return;
    }
    if (!_control.contains(m['type'])) onEvent(m);
  }

  void _scheduleRetry() {
    _auth?.cancel();
    if (_stopped) return;
    _retry?.cancel();
    _retry = Timer(const Duration(seconds: 5), _connect);
  }

  void stop() {
    _stopped = true;
    _auth?.cancel();
    _retry?.cancel();
    _ch?.sink.close();
  }
}
