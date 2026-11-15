import 'package:material_ui/material_ui.dart';

import '../app_state.dart';
import '../i18n.dart';
import '../models.dart';
import '../theme.dart';
import 'list_screen.dart';

/// Mes signalements et mes notifications.
class MineScreen extends StatefulWidget {
  const MineScreen({super.key, required this.onOpen, required this.onSeen});
  final void Function(Incident) onOpen;
  final VoidCallback onSeen;

  @override
  State<MineScreen> createState() => MineScreenState();
}

class MineScreenState extends State<MineScreen> {
  List<Incident> reports = [];
  List<AppNotification> notifs = [];
  bool loading = true;
  String? error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => reload());
  }

  Future<void> reload() async {
    final api = AppScope.of(context).api;
    try {
      final r = await api.myReports();
      final n = await api.notifications();
      if (!mounted) return;
      setState(() {
        reports = r;
        notifs = n;
        error = null;
      });
    } catch (e) {
      if (mounted) setState(() => error = e.toString());
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> _readAll() async {
    await AppScope.of(context).api.markNotificationsRead();
    await reload();
    widget.onSeen();
  }

  @override
  Widget build(BuildContext context) {
    final unread = notifs.where((n) => !n.read).length;
    return RefreshIndicator(
      onRefresh: reload,
      child: ListView(padding: const EdgeInsets.only(bottom: 24), children: [
        if (error != null) ListTile(leading: const Icon(Icons.cloud_off), title: Text(error!)),
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 4),
          child: Row(children: [
            Expanded(child: Text(tr('notifications'), style: Theme.of(context).textTheme.titleMedium)),
            if (unread > 0) TextButton(onPressed: _readAll, child: Text(tr('mark_all_read'))),
          ]),
        ),
        if (!loading && notifs.isEmpty) Padding(padding: const EdgeInsets.symmetric(horizontal: 16), child: Text(tr('notifs_empty'), style: const TextStyle(color: Brand.muted))),
        for (final n in notifs.take(10))
          ListTile(
            dense: true,
            leading: Icon(n.read ? Icons.notifications_none : Icons.notifications_active, color: n.read ? Brand.muted : Brand.red),
            // messages rédigés par le serveur en français (traduction prévue côté serveur)
            title: Text(n.message, style: TextStyle(fontWeight: n.read ? FontWeight.normal : FontWeight.w600)),
            subtitle: Text(ago(n.createdAt)),
            onTap: () {
              final inc = reports.where((r) => r.id == n.incidentId);
              if (inc.isNotEmpty) widget.onOpen(inc.first);
            },
          ),
        const Divider(height: 24),
        Padding(padding: const EdgeInsets.fromLTRB(16, 0, 16, 4), child: Text(tr('tab_mine'), style: Theme.of(context).textTheme.titleMedium)),
        if (!loading && reports.isEmpty) Padding(padding: const EdgeInsets.all(16), child: Text(tr('mine_empty'), style: const TextStyle(color: Brand.muted))),
        for (final r in reports) IncidentTile(r, onTap: () => widget.onOpen(r)),
      ]),
    );
  }
}
