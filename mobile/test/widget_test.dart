import 'dart:convert';

import 'package:aquapulse_tn/api.dart';
import 'package:aquapulse_tn/app_state.dart';
import 'package:aquapulse_tn/live.dart';
import 'package:aquapulse_tn/main.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

http.Response _json(Object body, [int status = 200]) =>
    http.Response.bytes(utf8.encode(jsonEncode(body)), status, headers: {'content-type': 'application/json'});

AppState _state(MockClient client) => AppState(Api(baseUrl: 'http://x', store: MemoryTokenStore(), client: client));

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  testWidgets("écran de connexion, passage à l'arabe (droite à gauche)", (tester) async {
    final state = _state(MockClient((r) async => _json({})));
    await tester.pumpWidget(EcoAlertApp(state: state));
    await state.init();
    await tester.pumpAndSettle();
    expect(find.text('Se connecter'), findsOneWidget);
    expect(Directionality.of(tester.element(find.byKey(const Key('email')))), TextDirection.ltr);

    await tester.tap(find.byKey(const Key('lang')));
    await tester.pumpAndSettle();
    expect(find.text('الدخول'), findsOneWidget);
    expect(Directionality.of(tester.element(find.text('الدخول'))), TextDirection.rtl);
  });

  testWidgets('double authentification : le champ du code apparaît quand le serveur le demande', (tester) async {
    final state = _state(MockClient((r) async {
      final body = jsonDecode(r.body) as Map<String, dynamic>;
      if (body['otp'] == null) {
        return _json({'detail': {'code': 'mfa_required', 'message': 'Saisissez le code à 6 chiffres de votre application d\'authentification.'}}, 401);
      }
      return _json({'detail': {'code': 'mfa_invalid', 'message': 'Code de double authentification incorrect.'}}, 401);
    }));
    await tester.pumpWidget(EcoAlertApp(state: state));
    await state.init();
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('email')), 'agent@test.tn');
    await tester.enterText(find.byKey(const Key('password')), 'Agent-pass-1');
    await tester.tap(find.byKey(const Key('submit')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('otp')), findsOneWidget);
    await tester.enterText(find.byKey(const Key('otp')), '123456');
    await tester.tap(find.byKey(const Key('submit')));
    await tester.pumpAndSettle();
    expect(find.text('Code de double authentification incorrect.'), findsOneWidget);
  });

  testWidgets('création de compte avec vérification d\'e-mail : retour à la connexion avec un message', (tester) async {
    final state = _state(MockClient((r) async => _json({'id': 3, 'status': 'active', 'email_verification': true}, 201)));
    await tester.pumpWidget(EcoAlertApp(state: state));
    await state.init();
    await tester.pumpAndSettle();
    await tester.tap(find.text('Créer un compte citoyen').first);
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('name')), 'Amira');
    await tester.enterText(find.byKey(const Key('email')), 'amira@test.tn');
    await tester.enterText(find.byKey(const Key('password')), 'Motdepasse1');
    await tester.tap(find.byKey(const Key('submit')));
    await tester.pumpAndSettle();
    expect(find.textContaining('Ouvrez le lien reçu par e-mail'), findsOneWidget);
    expect(find.text('Se connecter'), findsOneWidget);
  });

  testWidgets('agent STEG : espace agent, filtres, anomalies, résolution avec compte rendu obligatoire', (tester) async {
    Live.enabled = false;
    final sent = <String, dynamic>{};
    var state0 = 'in_progress';
    Map<String, dynamic> inc() => {
          'id': 41, 'net': 'elec', 'kind': "Coupure d'électricité", 'src': 'citizen', 'gov': 'Tunis', 'place': 'Signalement citoyen',
          'delegation': 'Bab Bhar', 'lat': 36.8, 'lng': 10.18, 'level': 'mid', 'users': 3, 'eta': 'Non estimé', 'state': state0,
          'status': 'x', 'desc': 'Plus de courant', 't': 1700000000000, 'updated': 1700000000000,
          'next': state0 == 'in_progress' ? ['resolved', 'assigned'] : ['in_progress'],
        };
    final state = _state(MockClient((r) async {
      final p = r.url.path;
      if (p == '/api/auth/login') {
        return _json({'access_token': 'a', 'token': 'a', 'refresh_token': 'r',
          'user': {'id': 9, 'email': 'steg@test.tn', 'name': 'Agent', 'role': 'steg', 'matricule': 'STEG-00001', 'govs': ['Tunis']}});
      }
      if (p == '/api/agent/incidents') return _json([inc()]);
      if (p == '/api/agent/anomalies') {
        return _json({'surge_ready': false, 'history_days': 3, 'rules': [], 'anomalies': [
          {'type': 'repeat', 'net': 'elec', 'gov': 'Tunis', 'delegation': 'Bab Bhar', 'severity': 'mid', 'count': 3, 'incident_ids': [41], 'explanation': '…'}]});
      }
      if (p.endsWith('/transition')) {
        sent.addAll(jsonDecode(r.body) as Map<String, dynamic>);
        state0 = 'resolved';
        return _json(inc());
      }
      if (p.endsWith('/history')) return _json({'incident_id': 41, 'state': state0, 'events': []});
      return _json([]);                                  // commentaires, photos, interventions
    }));
    await tester.pumpWidget(EcoAlertApp(state: state));
    await state.init();
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('email')), 'steg@test.tn');
    await tester.enterText(find.byKey(const Key('password')), 'Agent-pass-1');
    await tester.tap(find.byKey(const Key('submit')));
    await tester.pumpAndSettle();

    expect(find.text('EcoAlert TN · Agent STEG'), findsOneWidget);
    expect(find.byKey(const Key('agent_inc_41')), findsNothing);          // « À traiter » : rien
    await tester.tap(find.text('Carte'));                                 // la carte montre les incidents en cours,
    await tester.pumpAndSettle();                                          // quel que soit le filtre de la liste
    expect(find.byKey(const Key('marker_41')), findsOneWidget);
    await tester.tap(find.text('Incidents'));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('filter_doing')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('agent_inc_41')), findsOneWidget);

    await tester.tap(find.text('Anomalies'));
    await tester.pumpAndSettle();
    expect(find.textContaining('3 incidents en 30 jours dans la délégation Bab Bhar'), findsOneWidget);
    expect(find.textContaining('4 semaines'), findsOneWidget);
    await tester.tap(find.text('Incidents'));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('agent_inc_41')));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.byKey(const Key('go_resolved')), 200);
    await tester.tap(find.byKey(const Key('go_resolved')));
    await tester.pumpAndSettle();
    final ok = find.byKey(const Key('transition_ok'));
    expect(tester.widget<FilledButton>(ok).onPressed, isNull);           // compte rendu obligatoire
    await tester.enterText(find.byKey(const Key('transition_note')), 'Câble remplacé');
    await tester.pumpAndSettle();
    await tester.tap(ok);
    await tester.pumpAndSettle();
    expect(sent, {'to': 'resolved', 'note': 'Câble remplacé'});
    expect(find.text('État mis à jour'), findsOneWidget);
    Live.enabled = true;
  });

  testWidgets("demande de compte agent depuis l'écran de connexion", (tester) async {
    Map<String, dynamic>? sent;
    final state = _state(MockClient((r) async {
      if (r.url.path == '/api/auth/register-agent') {
        sent = jsonDecode(r.body) as Map<String, dynamic>;
        return _json({'id': 5, 'status': 'pending'}, 201);
      }
      return _json({});
    }));
    await tester.pumpWidget(EcoAlertApp(state: state));
    await state.init();
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('agent_request')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('SONEDE'));
    await tester.enterText(find.byKey(const Key('ar_name')), 'Agent Eau');
    await tester.enterText(find.byKey(const Key('ar_email')), 'Eau@Test.tn');
    await tester.enterText(find.byKey(const Key('ar_mat')), 'son-1234');
    await tester.enterText(find.byKey(const Key('ar_pwd')), 'Motdepasse1');
    await tester.ensureVisible(find.byKey(const Key('ar_send')));
    await tester.tap(find.byKey(const Key('ar_send')));
    await tester.pumpAndSettle();
    expect(sent, {'name': 'Agent Eau', 'email': 'eau@test.tn', 'password': 'Motdepasse1', 'org': 'sonede', 'matricule': 'SON-1234'});
    expect(find.textContaining("validation par l'administrateur"), findsOneWidget);
  });

  testWidgets('administrateur : onglet Admin, validation d\'un agent avec son périmètre', (tester) async {
    Live.enabled = false;
    Map<String, dynamic>? approved;
    final state = _state(MockClient((r) async {
      final p = r.url.path;
      if (p == '/api/auth/login') {
        return _json({'access_token': 'a', 'token': 'a', 'refresh_token': 'r',
          'user': {'id': 1, 'email': 'admin@test.tn', 'name': 'Admin', 'role': 'admin', 'govs': []}});
      }
      if (p == '/api/admin/stats') {
        return _json({'pending_users': 1, 'users': {'citizen': 4, 'steg': 1, 'sonede': 0, 'admin': 1},
          'incidents': {'open': 3, 'unconfirmed_reports': 2, 'resolved': 1}});
      }
      if (p == '/api/admin/users') {
        return _json([{'id': 7, 'email': 'steg2@test.tn', 'name': 'Nouvel Agent', 'role': 'steg', 'matricule': 'STEG-7',
          'status': approved == null ? 'pending' : 'active', 'govs': [], 'mfa_enabled': false}]);
      }
      if (p == '/api/governorates') return _json([{'name': 'Ariana', 'lat': 36.86, 'lng': 10.19}, {'name': 'Tunis', 'lat': 36.8, 'lng': 10.18}]);
      if (p == '/api/admin/users/7/approve') {
        approved = jsonDecode(r.body) as Map<String, dynamic>;
        return _json({});
      }
      if (p == '/api/agent/anomalies') return _json({'surge_ready': true, 'history_days': 40, 'rules': [], 'anomalies': []});
      return _json([]);
    }));
    await tester.pumpWidget(EcoAlertApp(state: state));
    await state.init();
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('email')), 'admin@test.tn');
    await tester.enterText(find.byKey(const Key('password')), 'Admin-pass-1');
    await tester.tap(find.byKey(const Key('submit')));
    await tester.pumpAndSettle();
    expect(find.text('EcoAlert TN · Administrateur'), findsOneWidget);
    await tester.tap(find.text('Admin'));
    await tester.pumpAndSettle();
    expect(find.text('En attente : 1'), findsOneWidget);
    await tester.tap(find.byKey(const Key('user_7')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Valider (choisir le périmètre)'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Tunis'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Confirmer'));
    await tester.pumpAndSettle();
    expect(approved, {'govs': ['Tunis']});
    Live.enabled = true;
  });

  testWidgets('Green Impact dans l\'application : chiffres réels, volume d\'eau « non calculé »', (tester) async {
    Live.enabled = false;
    Map<String, dynamic> net(int n) => {'incidents': n, 'resolved': 1, 'open': n - 1, 'rejected': 0, 'resolution_rate': 1 / n,
      'citizen_reports': 2, 'repair_hours': {'samples': 1, 'median': 5.0, 'p90': 5.0}, 'by_gov': [{'gov': 'Tunis', 'total': n, 'resolved': 1, 'open': n - 1}],
      'weekly': [], 'by_kind': {}};
    final state = _state(MockClient((r) async {
      final p = r.url.path;
      if (p == '/api/auth/login') {
        return _json({'access_token': 'a', 'token': 'a', 'refresh_token': 'r', 'user': {'id': 3, 'email': 'c@test.tn', 'name': 'C', 'role': 'citizen'}});
      }
      if (p == '/api/green') {
        return _json({'days': 90, 'water': {...net(4), 'leaks': {'reported': 3, 'resolved': 1}, 'water_saved_liters': null},
          'elec': {...net(2), 'consumption_kwh': null}});
      }
      return _json([]);
    }));
    await tester.pumpWidget(EcoAlertApp(state: state));
    await state.init();
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('email')), 'c@test.tn');
    await tester.enterText(find.byKey(const Key('password')), 'Citoyen-pass-1');
    await tester.tap(find.byKey(const Key('submit')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Compte'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.byKey(const Key('info_green')), 200);
    await tester.tap(find.byKey(const Key('info_green')));
    await tester.pumpAndSettle();
    expect(find.text("Fuites d'eau signalées"), findsOneWidget);
    expect(find.text('5.0 h'), findsWidgets);
    await tester.scrollUntilVisible(find.textContaining('Volume d\'eau économisé : non calculé'), 200);
    expect(find.textContaining('Volume d\'eau économisé : non calculé'), findsOneWidget);
    Live.enabled = true;
  });
}
