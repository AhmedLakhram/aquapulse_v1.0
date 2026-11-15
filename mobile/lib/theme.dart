import 'package:material_ui/material_ui.dart';

/// Couleurs du site (frontend/assets/common.css) : bleu nuit, turquoise de l'eau, ambre de l'électricité.
class Brand {
  static const navy = Color(0xFF0A2540);
  static const teal = Color(0xFF0FB5BA);
  static const amber = Color(0xFFF5A300);
  static const red = Color(0xFFE70013);           // rouge du drapeau
  static const ai = Color(0xFF6A4FB8);
  static const muted = Color(0xFF5F7184);

  static Color level(String l) => switch (l) {
        'high' => const Color(0xFFD6342C),
        'mid' => const Color(0xFFF08A00),
        _ => const Color(0xFF2E9E5B),
      };

  static Color net(String n) => n == 'elec' ? amber : teal;

  static Color state(String s) => switch (s) {
        'reported' || 'verifying' => const Color(0xFFB35F00),
        'accepted' || 'assigned' => const Color(0xFF2F6FB5),
        'in_progress' => const Color(0xFF0A7F84),
        'resolved' => const Color(0xFF267F4B),
        'rejected' => const Color(0xFF6B717A),
        _ => ai,
      };
}

ThemeData buildTheme() {
  final scheme = ColorScheme.fromSeed(seedColor: Brand.navy, primary: Brand.navy, secondary: Brand.teal);
  return ThemeData(
    colorScheme: scheme,
    useMaterial3: true,
    appBarTheme: const AppBarTheme(backgroundColor: Brand.navy, foregroundColor: Colors.white),
    inputDecorationTheme: const InputDecorationTheme(border: OutlineInputBorder()),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48), backgroundColor: Brand.navy),
    ),
  );
}

/// Petite étiquette colorée (statut, niveau, source).
class Tag extends StatelessWidget {
  const Tag(this.text, this.color, {super.key});
  final String text;
  final Color color;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
        decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(10)),
        child: Text(text, style: const TextStyle(color: Colors.white, fontSize: 11.5, fontWeight: FontWeight.w600)),
      );
}

void showMessage(BuildContext context, String text, {bool error = false}) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(text), backgroundColor: error ? const Color(0xFFB3261E) : null));
}
