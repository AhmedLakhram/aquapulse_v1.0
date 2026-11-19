import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../api.dart';
import '../app_state.dart';
import '../i18n.dart';
import '../theme.dart';

/// Demande de compte agent STEG ou SONEDE (activé après validation par l'administrateur), comme le site.
class AgentRequestScreen extends StatefulWidget {
  const AgentRequestScreen({super.key});
  @override
  State<AgentRequestScreen> createState() => _AgentRequestScreenState();
}

class _AgentRequestScreenState extends State<AgentRequestScreen> {
  final name = TextEditingController(), email = TextEditingController(), pwd = TextEditingController(), mat = TextEditingController();
  String org = 'steg';
  bool busy = false;

  @override
  void dispose() {
    for (final c in [name, email, pwd, mat]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _send() async {
    if ([name, email, pwd, mat].any((c) => c.text.trim().isEmpty)) return showMessage(context, tr('fill_fields'), error: true);
    setState(() => busy = true);
    try {
      await AppScope.of(context).api.registerAgent(name.text, email.text, pwd.text, org, mat.text);
      if (!mounted) return;
      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          content: Text(tr('agent_request_sent')),
          actions: [TextButton(onPressed: () => Navigator.pop(ctx), child: Text(tr('close')))],
        ),
      );
      if (mounted) Navigator.of(context).pop();
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(tr('agent_request'))),
        body: ListView(padding: const EdgeInsets.all(16), children: [
          Text(tr('agent_request_help'), style: const TextStyle(color: Brand.muted)),
          const SizedBox(height: 12),
          SegmentedButton<String>(
            segments: [
              ButtonSegment(value: 'steg', icon: const Icon(Icons.bolt), label: const Text('STEG')),
              ButtonSegment(value: 'sonede', icon: const Icon(Icons.water_drop), label: const Text('SONEDE')),
            ],
            selected: {org},
            onSelectionChanged: (s) => setState(() => org = s.first),
          ),
          const SizedBox(height: 12),
          TextField(key: const Key('ar_name'), controller: name, decoration: InputDecoration(labelText: tr('full_name'))),
          const SizedBox(height: 12),
          TextField(key: const Key('ar_email'), controller: email, keyboardType: TextInputType.emailAddress, textDirection: TextDirection.ltr, decoration: InputDecoration(labelText: tr('email'))),
          const SizedBox(height: 12),
          TextField(key: const Key('ar_mat'), controller: mat, textCapitalization: TextCapitalization.characters, decoration: InputDecoration(labelText: tr('matricule'), helperText: tr('matricule_help'))),
          const SizedBox(height: 12),
          TextField(key: const Key('ar_pwd'), controller: pwd, obscureText: true, decoration: InputDecoration(labelText: tr('password'), helperText: tr('password_rule'))),
          const SizedBox(height: 16),
          FilledButton(key: const Key('ar_send'), onPressed: busy ? null : _send, child: Text(tr('agent_request_send'))),
        ]),
      );
}

/// Double authentification (agents et administrateur) : activation avec une application d'authentification,
/// désactivation avec le mot de passe et un code. Même fonctionnement que le site.
class MfaScreen extends StatefulWidget {
  const MfaScreen({super.key});
  @override
  State<MfaScreen> createState() => _MfaScreenState();
}

class _MfaScreenState extends State<MfaScreen> {
  bool? enabled;
  Map<String, dynamic>? setup;
  final code = TextEditingController(), pwd = TextEditingController();
  bool busy = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      try {
        final e = await AppScope.of(context).api.mfaStatus();
        if (mounted) setState(() => enabled = e);
      } on ApiError catch (e) {
        if (mounted) showMessage(context, e.message, error: true);
      }
    });
  }

  @override
  void dispose() {
    code.dispose();
    pwd.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() f) async {
    setState(() => busy = true);
    try {
      await f();
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = AppScope.of(context).api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('mfa_title'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        if (enabled == null) const Center(child: CircularProgressIndicator()),
        if (enabled == true) ...[
          ListTile(leading: const Icon(Icons.verified_user, color: Color(0xFF2E9E5B)), title: Text(tr('mfa_on'))),
          Text(tr('mfa_disable_help'), style: const TextStyle(color: Brand.muted)),
          const SizedBox(height: 12),
          TextField(controller: pwd, obscureText: true, decoration: InputDecoration(labelText: tr('password'))),
          const SizedBox(height: 12),
          TextField(controller: code, keyboardType: TextInputType.number, decoration: InputDecoration(labelText: tr('otp_code'), hintText: tr('otp_hint'))),
          const SizedBox(height: 12),
          OutlinedButton(
            onPressed: busy ? null : () => _run(() async {
              await api.mfaDisable(pwd.text, code.text.trim());
              if (!mounted) return;
              setState(() => enabled = false);
              showMessage(this.context, tr('mfa_disabled'));
            }),
            child: Text(tr('mfa_disable')),
          ),
        ],
        if (enabled == false && setup == null) ...[
          ListTile(leading: const Icon(Icons.shield_outlined), title: Text(tr('mfa_off'))),
          Text(tr('mfa_help'), style: const TextStyle(color: Brand.muted)),
          const SizedBox(height: 12),
          FilledButton(
            key: const Key('mfa_setup'),
            onPressed: busy ? null : () => _run(() async {
              final s = await api.mfaSetup();
              if (mounted) setState(() => setup = s);
            }),
            child: Text(tr('mfa_start')),
          ),
        ],
        if (enabled == false && setup != null) ...[
          Text(tr('mfa_step1')),
          const SizedBox(height: 8),
          SelectableText('${setup!['secret']}', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, letterSpacing: 1.5)),
          TextButton.icon(
            icon: const Icon(Icons.copy),
            label: Text(tr('copy_key')),
            onPressed: () {
              Clipboard.setData(ClipboardData(text: '${setup!['secret']}'));
              showMessage(context, tr('copied'));
            },
          ),
          const SizedBox(height: 8),
          Text(tr('mfa_step2')),
          const SizedBox(height: 8),
          TextField(key: const Key('mfa_code'), controller: code, keyboardType: TextInputType.number, decoration: InputDecoration(labelText: tr('otp_code'), hintText: tr('otp_hint'))),
          const SizedBox(height: 12),
          FilledButton(
            onPressed: busy ? null : () => _run(() async {
              await api.mfaEnable(code.text.trim());
              if (!mounted) return;
              setState(() {
                enabled = true;
                setup = null;
                code.clear();
              });
              showMessage(this.context, tr('mfa_enabled'));
            }),
            child: Text(tr('mfa_enable')),
          ),
        ],
      ]),
    );
  }
}
