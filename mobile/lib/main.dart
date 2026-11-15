import 'package:material_ui/material_ui.dart';

import 'api.dart';
import 'app_state.dart';
import 'screens/auth_screen.dart';
import 'screens/home_screen.dart';
import 'theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  final state = AppState(Api());
  runApp(AquaPulseApp(state: state));
  state.init();
}

class AquaPulseApp extends StatelessWidget {
  const AquaPulseApp({super.key, required this.state});
  final AppState state;

  @override
  Widget build(BuildContext context) {
    return AppScope(
      state: state,
      child: ListenableBuilder(
        listenable: state,
        builder: (context, _) => MaterialApp(
          title: 'AquaPulse TN',
          debugShowCheckedModeBanner: false,
          theme: buildTheme(),
          // Arabe : mise en page de droite à gauche automatique
          locale: Locale(state.lang),
          supportedLocales: const [Locale('fr'), Locale('ar')],
          localizationsDelegates: GlobalMaterialLocalizations.delegates,
          home: !state.ready
              ? const Scaffold(body: Center(child: CircularProgressIndicator()))
              : state.loggedIn
                  ? const HomeScreen()
                  : const AuthScreen(),
        ),
      ),
    );
  }
}
