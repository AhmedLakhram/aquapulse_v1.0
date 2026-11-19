import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api.dart';
import 'i18n.dart';

/// État global : session et langue. Les écrans l'écoutent pour se redessiner.
class AppState extends ChangeNotifier {
  AppState(this.api) {
    api.onSessionLost = () => notifyListeners();
  }

  final Api api;
  bool ready = false;
  String lang = 'fr';

  bool get loggedIn => api.loggedIn;

  Future<void> init() async {
    try {
      final p = await SharedPreferences.getInstance();
      lang = p.getString('lang') ?? 'fr';     // la langue n'est pas une donnée sensible
    } catch (_) {}
    currentLang = lang;
    await api.restore();
    ready = true;
    notifyListeners();
  }

  Future<void> setLang(String l) async {
    lang = currentLang = l;
    try {
      (await SharedPreferences.getInstance()).setString('lang', l);
    } catch (_) {}
    notifyListeners();
  }

  Future<void> login(String email, String password, {String? otp}) async {
    await api.login(email, password, otp: otp);
    notifyListeners();
  }

  Future<void> logout() async {
    await api.logout();
    notifyListeners();
  }

  Future<void> deleteAccount(String password) async {
    await api.deleteAccount(password);
    notifyListeners();
  }
}

/// Accès à l'état depuis n'importe quel écran.
class AppScope extends InheritedNotifier<AppState> {
  const AppScope({super.key, required AppState state, required super.child}) : super(notifier: state);

  static AppState of(BuildContext context) => context.dependOnInheritedWidgetOfExactType<AppScope>()!.notifier!;
}
