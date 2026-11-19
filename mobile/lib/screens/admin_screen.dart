import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../api.dart';
import '../app_state.dart';
import '../i18n.dart';
import '../theme.dart';
import 'incident_sheet.dart' show formatDate;
import 'info_screens.dart' show loadGovs;

/// Administration (compte administrateur) : statistiques, comptes (validation des agents avec périmètre,
/// refus, suspension, réactivation, double authentification, mot de passe provisoire), journal d'audit,
/// bêta Android (testeurs, versions, retours). L'envoi d'un fichier APK reste sur le site (ordinateur).
class AdminTab extends StatefulWidget {
  const AdminTab({super.key});
  @override
  State<AdminTab> createState() => _AdminTabState();
}

class _AdminTabState extends State<AdminTab> {
  int section = 0;

  @override
  Widget build(BuildContext context) => Column(children: [
        Padding(
          padding: const EdgeInsets.all(8),
          child: SegmentedButton<int>(
            showSelectedIcon: false,
            segments: [
              ButtonSegment(value: 0, label: Text(tr('adm_users'))),
              ButtonSegment(value: 1, label: Text(tr('adm_audit'))),
              ButtonSegment(value: 2, label: Text(tr('adm_beta'))),
            ],
            selected: {section},
            onSelectionChanged: (s) => setState(() => section = s.first),
          ),
        ),
        Expanded(child: [const _Users(), const _Audit(), const _Beta()][section]),
      ]);
}

Future<String?> askText(BuildContext context, String title, String label, {bool required = false}) async {
  final c = TextEditingController();
  final ok = await showDialog<bool>(
    context: context,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, set) => AlertDialog(
        title: Text(title),
        content: TextField(controller: c, maxLength: 200, onChanged: (_) => set(() {}), decoration: InputDecoration(labelText: label)),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('cancel'))),
          TextButton(onPressed: required && c.text.trim().isEmpty ? null : () => Navigator.pop(ctx, true), child: Text(tr('confirm'))),
        ],
      ),
    ),
  );
  return ok == true ? c.text.trim() : null;
}

Future<bool> askConfirm(BuildContext context, String text) async =>
    await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(content: Text(text), actions: [
        TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('cancel'))),
        TextButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('confirm'))),
      ]),
    ) ==
    true;

/// Choix des gouvernorats d'un agent (aucun : toute la Tunisie).
Future<List<String>?> pickGovs(BuildContext context, List<String> current) async {
  final all = (await loadGovs(AppScope.of(context).api)).map((g) => g.name).toList();
  if (!context.mounted) return null;
  final sel = {...current};
  return showDialog<List<String>>(
    context: context,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, set) => AlertDialog(
        title: Text(tr('perimeter')),
        content: SizedBox(
          width: double.maxFinite,
          child: ListView(shrinkWrap: true, children: [
            Text(tr('perimeter_help'), style: const TextStyle(color: Brand.muted)),
            for (final g in all)
              CheckboxListTile(dense: true, value: sel.contains(g), title: Text(g), onChanged: (v) => set(() => v == true ? sel.add(g) : sel.remove(g))),
          ]),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: Text(tr('cancel'))),
          TextButton(onPressed: () => Navigator.pop(ctx, sel.toList()), child: Text(tr('confirm'))),
        ],
      ),
    ),
  );
}

class _Users extends StatefulWidget {
  const _Users();
  @override
  State<_Users> createState() => _UsersState();
}

class _UsersState extends State<_Users> {
  Map<String, dynamic>? stats;
  List<dynamic> users = [];
  String filter = 'pending';
  String? error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => load());
  }

  Future<void> load() async {
    final api = AppScope.of(context).api;
    try {
      final s = await api.adminStats();
      final u = await api.adminUsers();
      if (mounted) {
        setState(() {
          stats = s;
          users = u;
          error = null;
        });
      }
    } on ApiError catch (e) {
      if (mounted) setState(() => error = e.message);
    }
  }

  Future<void> act(Future<dynamic> Function() f, String done) async {
    try {
      await f();
      if (mounted) showMessage(context, done);
      await load();
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    }
  }

  Future<void> menu(Map u) async {
    final api = AppScope.of(context).api;
    final id = u['id'] as int;
    final agent = u['role'] == 'steg' || u['role'] == 'sonede';
    final choice = await showModalBottomSheet<String>(
      context: context,
      builder: (ctx) => SafeArea(
        child: Wrap(children: [
          ListTile(title: Text('${u['name']}'), subtitle: Text('${u['email']}', textDirection: TextDirection.ltr)),
          if (u['status'] == 'pending' && agent) ListTile(leading: const Icon(Icons.check), title: Text(tr('adm_approve')), onTap: () => Navigator.pop(ctx, 'approve')),
          if (u['status'] == 'pending') ListTile(leading: const Icon(Icons.close), title: Text(tr('adm_reject')), onTap: () => Navigator.pop(ctx, 'reject')),
          if (u['status'] == 'active') ListTile(leading: const Icon(Icons.block), title: Text(tr('adm_suspend')), onTap: () => Navigator.pop(ctx, 'suspend')),
          if (u['status'] == 'suspended') ListTile(leading: const Icon(Icons.restart_alt), title: Text(tr('adm_reactivate')), onTap: () => Navigator.pop(ctx, 'reactivate')),
          if (agent && u['status'] == 'active') ListTile(leading: const Icon(Icons.map), title: Text(tr('adm_perimeter')), onTap: () => Navigator.pop(ctx, 'govs')),
          if (u['mfa_enabled'] == true) ListTile(leading: const Icon(Icons.phonelink_erase), title: Text(tr('adm_mfa_reset')), onTap: () => Navigator.pop(ctx, 'mfa-reset')),
          ListTile(leading: const Icon(Icons.password), title: Text(tr('adm_temp_pwd')), onTap: () => Navigator.pop(ctx, 'temp-password')),
        ]),
      ),
    );
    if (choice == null || !mounted) return;
    switch (choice) {
      case 'approve':
        final g = await pickGovs(context, const []);
        if (g != null) await act(() => api.adminUser(id, 'approve', {'govs': g}), tr('adm_done'));
      case 'reject' || 'suspend':
        final note = await askText(context, tr(choice == 'reject' ? 'adm_reject' : 'adm_suspend'), tr('adm_note'));
        if (note != null) await act(() => api.adminUser(id, choice, {'note': note}), tr('adm_done'));
      case 'reactivate':
        await act(() => api.adminUser(id, 'reactivate'), tr('adm_done'));
      case 'govs':
        final g = await pickGovs(context, ((u['govs'] as List?) ?? const []).map((e) => '$e').toList());
        if (g != null) await act(() => api.adminPerimeter(id, g), tr('adm_done'));
      case 'mfa-reset':
        if (await askConfirm(context, tr('adm_mfa_confirm'))) await act(() => api.adminUser(id, 'mfa-reset'), tr('adm_done'));
      case 'temp-password':
        if (!await askConfirm(context, tr('adm_temp_confirm', {'email': '${u['email']}'}))) return;
        try {
          final r = await api.adminUser(id, 'temp-password');
          if (!mounted) return;
          await showDialog<void>(
            context: context,
            builder: (ctx) => AlertDialog(
              title: Text(tr('adm_temp_pwd')),
              content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(tr('adm_temp_show')),
                const SizedBox(height: 8),
                SelectableText('${r['password']}', style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800, letterSpacing: 1.2)),
              ]),
              actions: [
                TextButton(onPressed: () => Clipboard.setData(ClipboardData(text: '${r['password']}')), child: Text(tr('copy_key'))),
                TextButton(onPressed: () => Navigator.pop(ctx), child: Text(tr('close'))),
              ],
            ),
          );
          await load();
        } on ApiError catch (e) {
          if (mounted) showMessage(context, e.message, error: true);
        }
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = stats;
    final shown = users.where((u) => filter == 'all' || u['status'] == filter).toList();
    return RefreshIndicator(
      onRefresh: load,
      child: ListView(padding: const EdgeInsets.symmetric(horizontal: 8), children: [
        if (error != null) Padding(padding: const EdgeInsets.all(8), child: Text(error!, style: const TextStyle(color: Color(0xFFB3261E)))),
        if (s != null)
          Wrap(spacing: 6, runSpacing: 6, children: [
            for (final e in [
              ['adm_pending', s['pending_users']],
              ['adm_citizens', s['users']['citizen']],
              ['adm_agents', (s['users']['steg'] as num) + (s['users']['sonede'] as num)],
              ['adm_open', s['incidents']['open']],
              ['adm_unconfirmed', s['incidents']['unconfirmed_reports']],
              ['adm_resolved', s['incidents']['resolved']],
            ])
              Chip(label: Text('${tr(e[0] as String)} : ${e[1]}')),
          ]),
        const SizedBox(height: 6),
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: Row(children: [
            for (final f in ['pending', 'active', 'suspended', 'rejected', 'all'])
              Padding(
                padding: const EdgeInsets.only(right: 6),
                child: ChoiceChip(
                  label: Text('${tr('us_$f')} (${f == 'all' ? users.length : users.where((u) => u['status'] == f).length})'),
                  selected: filter == f,
                  onSelected: (_) => setState(() => filter = f),
                ),
              ),
          ]),
        ),
        if (shown.isEmpty) Padding(padding: const EdgeInsets.all(24), child: Center(child: Text(tr('agent_empty')))),
        for (final u in shown)
          ListTile(
            key: Key('user_${u['id']}'),
            title: Text('${u['name']}'),
            subtitle: Text([
              '${u['email']}',
              tr('role_${u['role']}'),
              if (u['matricule'] != null) '${u['matricule']}',
              if ((u['govs'] as List?)?.isNotEmpty ?? false) (u['govs'] as List).join(', '),
            ].join(' · ')),
            trailing: Text(tr('us_${u['status']}'), style: TextStyle(color: u['status'] == 'pending' ? Brand.red : Brand.muted)),
            onTap: u['role'] == 'admin' ? null : () => menu(u as Map),
          ),
      ]),
    );
  }
}

class _Audit extends StatefulWidget {
  const _Audit();
  @override
  State<_Audit> createState() => _AuditState();
}

class _AuditState extends State<_Audit> {
  List<dynamic>? log;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => load());
  }

  Future<void> load() async {
    try {
      final l = await AppScope.of(context).api.adminAudit();
      if (mounted) setState(() => log = l);
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    }
  }

  @override
  Widget build(BuildContext context) => RefreshIndicator(
        onRefresh: load,
        child: log == null
            ? ListView(children: const [Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator()))])
            : ListView.separated(
                itemCount: log!.length,
                separatorBuilder: (_, _) => const Divider(height: 1),
                itemBuilder: (_, k) {
                  final e = log![k];
                  return ListTile(
                    dense: true,
                    title: Text('${e['action']}${e['target'] != null ? ' #${e['target']}' : ''}', textDirection: TextDirection.ltr),
                    subtitle: Text('${formatDate(e['ts'] as int)} · ${e['username']}${(e['detail'] ?? '').toString().isNotEmpty ? '\n${e['detail']}' : ''}'),
                  );
                },
              ),
      );
}

class _Beta extends StatefulWidget {
  const _Beta();
  @override
  State<_Beta> createState() => _BetaState();
}

class _BetaState extends State<_Beta> {
  List<dynamic> releases = [], testers = [], feedback = [];
  final email = TextEditingController();
  bool loaded = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => load());
  }

  @override
  void dispose() {
    email.dispose();
    super.dispose();
  }

  Future<void> load() async {
    final api = AppScope.of(context).api;
    try {
      final r = await api.betaReleases(), t = await api.betaTesters(), f = await api.betaFeedback();
      if (mounted) {
        setState(() {
          releases = r;
          testers = t;
          feedback = f;
          loaded = true;
        });
      }
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    }
  }

  Future<void> act(Future<void> Function() f) async {
    try {
      await f();
      await load();
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = AppScope.of(context).api;
    Widget title(String k) => Padding(padding: const EdgeInsets.only(top: 14, bottom: 4), child: Text(tr(k), style: Theme.of(context).textTheme.titleMedium));
    return RefreshIndicator(
      onRefresh: load,
      child: ListView(padding: const EdgeInsets.symmetric(horizontal: 12), children: [
        if (!loaded) const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator())),
        title('beta_releases'),
        Text(tr('beta_upload_site'), style: const TextStyle(color: Brand.muted, fontSize: 12.5)),
        for (final r in releases)
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text('${r['version_name']} (${r['version_code']})'),
            subtitle: Text('${((r['size'] as num) / 1048576).toStringAsFixed(1)} Mo · ${tr('beta_downloads', {'n': '${r['downloads'] ?? 0}'})}\n${'${r['sha256']}'.substring(0, 16)}…',
                textDirection: TextDirection.ltr),
            isThreeLine: true,
            trailing: Switch(
              value: r['published'] == true,
              onChanged: (v) async {
                if (await askConfirm(context, tr(v ? 'beta_publish_confirm' : 'beta_unpublish_confirm'))) await act(() => api.betaPublish(r['id'] as int, v));
              },
            ),
          ),
        title('beta_testers'),
        Row(children: [
          Expanded(child: TextField(controller: email, keyboardType: TextInputType.emailAddress, textDirection: TextDirection.ltr, decoration: InputDecoration(labelText: tr('email')))),
          const SizedBox(width: 8),
          FilledButton(
            style: FilledButton.styleFrom(minimumSize: const Size(0, 48)),
            onPressed: () => act(() async {
              await api.betaAddTester(email.text);
              email.clear();
            }),
            child: Text(tr('beta_accept')),
          ),
        ]),
        for (final t in testers)
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text('${t['name']}'),
            subtitle: Text('${t['email']} · ${tr('bt_${t['status']}')}${(t['note'] ?? '').toString().isNotEmpty ? '\n${t['note']}' : ''}'),
            trailing: t['status'] == 'active'
                ? TextButton(onPressed: () => act(() => api.betaTester(t['id'] as int, 'revoked')), child: Text(tr('beta_revoke')))
                : TextButton(onPressed: () => act(() => api.betaTester(t['id'] as int, 'active')), child: Text(tr('beta_accept'))),
          ),
        title('beta_feedback'),
        if (feedback.isEmpty) Text(tr('beta_no_feedback'), style: const TextStyle(color: Brand.muted)),
        for (final f in feedback)
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text('${f['message']}'),
            subtitle: Text('${f['email'] ?? '—'} · ${f['release'] ?? '—'}${f['rating'] != null ? ' · ${f['rating']}/5' : ''} · ${formatDate(f['created_at'] as int)}'),
            trailing: DropdownButton<String>(
              value: f['status'] as String,
              items: [for (final s in ['new', 'read', 'closed']) DropdownMenuItem(value: s, child: Text(tr('fb_$s')))],
              onChanged: (v) => act(() => api.betaFeedbackStatus(f['id'] as int, v!)),
            ),
          ),
        const SizedBox(height: 24),
      ]),
    );
  }
}
