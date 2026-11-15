import 'dart:convert';

import 'package:aquapulse_tn/api.dart';
import 'package:aquapulse_tn/app_state.dart';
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
    await tester.pumpWidget(AquaPulseApp(state: state));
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
    await tester.pumpWidget(AquaPulseApp(state: state));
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
    await tester.pumpWidget(AquaPulseApp(state: state));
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
}
