import 'package:material_ui/material_ui.dart';

import '../api.dart';
import '../app_state.dart';
import '../i18n.dart';
import '../theme.dart';
import 'account_screens.dart';

enum _Mode { login, register, forgot }

/// Connexion, création de compte citoyen et mot de passe oublié.
class AuthScreen extends StatefulWidget {
  const AuthScreen({super.key});
  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  _Mode mode = _Mode.login;
  final name = TextEditingController(), email = TextEditingController(), pwd = TextEditingController(), otp = TextEditingController();
  bool needOtp = false, busy = false, showResend = false;
  String? error, info;

  @override
  void dispose() {
    for (final c in [name, email, pwd, otp]) {
      c.dispose();
    }
    super.dispose();
  }

  void _go(_Mode m) => setState(() {
        mode = m;
        error = info = null;
        needOtp = showResend = false;
      });

  Future<void> _submit() async {
    final app = AppScope.of(context);
    setState(() {
      busy = true;
      error = info = null;
    });
    try {
      switch (mode) {
        case _Mode.login:
          if (email.text.trim().isEmpty || pwd.text.isEmpty) throw ApiError(0, tr('fill_fields'));
          await app.login(email.text, pwd.text, otp: needOtp ? otp.text.trim() : null);
        case _Mode.register:
          if (name.text.trim().length < 2 || email.text.trim().isEmpty || pwd.text.isEmpty) throw ApiError(0, tr('fill_fields'));
          final r = await app.api.register(name.text, email.text, pwd.text);
          if (r['email_verification'] == true) {
            _go(_Mode.login);
            setState(() => info = tr('registered_verify'));
          } else {
            await app.login(email.text, pwd.text);
          }
        case _Mode.forgot:
          if (email.text.trim().isEmpty) throw ApiError(0, tr('fill_fields'));
          await app.api.forgotPassword(email.text);
          setState(() => info = tr('forgot_sent'));
      }
    } on ApiError catch (e) {
      setState(() {
        if (e.code == 'mfa_required') {
          needOtp = true;                       // agent ou admin avec double authentification
          error = null;
          info = e.message;
        } else {
          error = e.message;
          showResend = e.code == 'email_unverified';
        }
      });
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _resend() async {
    try {
      await AppScope.of(context).api.resendVerification(email.text);
      setState(() {
        info = tr('forgot_sent');
        error = null;
        showResend = false;
      });
    } on ApiError catch (e) {
      setState(() => error = e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final title = switch (mode) { _Mode.login => tr('login'), _Mode.register => tr('register'), _Mode.forgot => tr('forgot') };
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Align(
              alignment: AlignmentDirectional.centerEnd,
              child: TextButton.icon(
                key: const Key('lang'),
                onPressed: () => app.setLang(app.lang == 'fr' ? 'ar' : 'fr'),
                icon: const Icon(Icons.translate),
                label: Text(tr('lang_other')),
              ),
            ),
            const SizedBox(height: 8),
            Row(children: [
              Image.asset('assets/logo.png', width: 48, height: 48),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(tr('app_name'), style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w800, color: Brand.navy)),
                  Text(tr('tagline'), style: const TextStyle(color: Brand.muted)),
                ]),
              ),
            ]),
            const SizedBox(height: 28),
            Text(title, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 16),
            if (mode == _Mode.forgot) Padding(padding: const EdgeInsets.only(bottom: 12), child: Text(tr('forgot_help'))),
            if (mode == _Mode.register) ...[
              TextField(key: const Key('name'), controller: name, decoration: InputDecoration(labelText: tr('full_name')),
                  textInputAction: TextInputAction.next, autofillHints: const [AutofillHints.name]),
              const SizedBox(height: 12),
            ],
            TextField(
              key: const Key('email'),
              controller: email,
              decoration: InputDecoration(labelText: tr('email')),
              keyboardType: TextInputType.emailAddress,
              textDirection: TextDirection.ltr,
              autofillHints: const [AutofillHints.email],
              textInputAction: TextInputAction.next,
            ),
            if (mode != _Mode.forgot) ...[
              const SizedBox(height: 12),
              TextField(
                key: const Key('password'),
                controller: pwd,
                obscureText: true,
                decoration: InputDecoration(
                    labelText: tr('password'), helperText: mode == _Mode.register ? tr('password_rule') : null, helperMaxLines: 2),
                autofillHints: [mode == _Mode.register ? AutofillHints.newPassword : AutofillHints.password],
                onSubmitted: (_) => _submit(),
              ),
            ],
            if (needOtp) ...[
              const SizedBox(height: 12),
              TextField(
                key: const Key('otp'),
                controller: otp,
                keyboardType: TextInputType.number,
                maxLength: 6,
                textDirection: TextDirection.ltr,
                autofillHints: const [AutofillHints.oneTimeCode],
                decoration: InputDecoration(labelText: tr('otp_code'), hintText: tr('otp_hint')),
              ),
            ],
            if (error != null)
              Padding(padding: const EdgeInsets.only(top: 12), child: Text(error!, style: const TextStyle(color: Color(0xFFB3261E)))),
            if (info != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(info!, style: const TextStyle(color: Color(0xFF267F4B)))),
            if (showResend) TextButton(onPressed: _resend, child: Text(tr('resend_verification'))),
            const SizedBox(height: 16),
            FilledButton(
              key: const Key('submit'),
              onPressed: busy ? null : _submit,
              child: busy
                  ? const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                  : Text(switch (mode) { _Mode.login => tr('sign_in'), _Mode.register => tr('register'), _Mode.forgot => tr('forgot_send') }),
            ),
            const SizedBox(height: 8),
            if (mode == _Mode.login) ...[
              TextButton(onPressed: () => _go(_Mode.register), child: Text(tr('register'))),
              TextButton(onPressed: () => _go(_Mode.forgot), child: Text(tr('forgot'))),
              TextButton(
                key: const Key('agent_request'),
                onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const AgentRequestScreen())),
                child: Text(tr('agent_request')),
              ),
            ] else
              TextButton(onPressed: () => _go(_Mode.login), child: Text(tr('have_account'))),
            const SizedBox(height: 16),
            Text(tr('privacy_note'), style: const TextStyle(color: Brand.muted, fontSize: 12.5)),
            const SizedBox(height: 6),
            Text(tr('beta_notice'), style: const TextStyle(color: Brand.muted, fontSize: 12.5)),
          ],
        ),
      ),
    );
  }
}
