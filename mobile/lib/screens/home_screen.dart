import 'package:material_ui/material_ui.dart';

import '../app_state.dart';
import '../i18n.dart';
import '../live.dart';
import '../models.dart';
import '../theme.dart';
import 'incident_sheet.dart';
import 'list_screen.dart';
import 'map_screen.dart';
import 'mine_screen.dart';
import 'report_screen.dart';

/// Écran principal : carte, liste, mes signalements, compte. Données partagées entre les onglets
/// et rechargées en direct (WebSocket) à chaque événement du serveur.
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});
  @override
  State<HomeScreen> createState() => HomeScreenState();
}

class HomeScreenState extends State<HomeScreen> {
  int tab = 0;
  List<Incident> incidents = [];
  bool loading = true;
  String? error;
  int unread = 0;
  Live? live;
  final mineKey = GlobalKey<MineScreenState>();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      reload();
      refreshUnread();
      final app = AppScope.of(context);
      live = Live(app.api, onEvent: (m) {
        if (m['type'] == 'notification') {
          refreshUnread();
          mineKey.currentState?.reload();
        } else {
          reload(silent: true);
        }
      })
        ..start();
    });
  }

  @override
  void dispose() {
    live?.stop();
    super.dispose();
  }

  Future<void> reload({bool silent = false}) async {
    if (!silent) setState(() => loading = true);
    try {
      final list = await AppScope.of(context).api.incidents();
      if (!mounted) return;
      setState(() {
        incidents = list;
        error = null;
      });
    } catch (e) {
      if (mounted && !silent) setState(() => error = e.toString());
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> refreshUnread() async {
    try {
      final n = await AppScope.of(context).api.notifications();
      if (mounted) setState(() => unread = n.where((x) => !x.read).length);
    } catch (_) {}
  }

  void openIncident(Incident i) => showIncidentSheet(context, i, onChanged: () {
        reload(silent: true);
        mineKey.currentState?.reload();
      });

  Future<void> openReport() async {
    final sent = await Navigator.of(context).push<bool>(MaterialPageRoute(builder: (_) => const ReportScreen()));
    if (sent == true) {
      reload(silent: true);
      mineKey.currentState?.reload();
    }
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      MapScreen(incidents: incidents, onOpen: openIncident),
      ListScreen(incidents: incidents, loading: loading, error: error, onRefresh: reload, onOpen: openIncident),
      MineScreen(key: mineKey, onOpen: openIncident, onSeen: refreshUnread),
      const _AccountTab(),
    ];
    return Scaffold(
      appBar: AppBar(
        title: Text(tr('app_name')),
        actions: [
          if (loading) const Padding(padding: EdgeInsets.all(16), child: SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))),
        ],
      ),
      body: IndexedStack(index: tab, children: pages),
      floatingActionButton: tab <= 1
          ? FloatingActionButton.extended(
              key: const Key('report'),
              onPressed: openReport,
              backgroundColor: Brand.red,
              foregroundColor: Colors.white,
              icon: const Icon(Icons.campaign),
              label: Text(tr('report')),
            )
          : null,
      bottomNavigationBar: NavigationBar(
        selectedIndex: tab,
        onDestinationSelected: (i) => setState(() => tab = i),
        destinations: [
          NavigationDestination(icon: const Icon(Icons.map_outlined), selectedIcon: const Icon(Icons.map), label: tr('tab_map')),
          NavigationDestination(icon: const Icon(Icons.list_alt), label: tr('tab_list')),
          NavigationDestination(
            icon: Badge(isLabelVisible: unread > 0, label: Text('$unread'), child: const Icon(Icons.inbox_outlined)),
            label: tr('tab_mine'),
          ),
          NavigationDestination(icon: const Icon(Icons.person_outline), label: tr('tab_account')),
        ],
      ),
    );
  }
}

class _AccountTab extends StatelessWidget {
  const _AccountTab();

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final u = app.api.user!;
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        ListTile(
          leading: const CircleAvatar(backgroundColor: Brand.navy, child: Icon(Icons.person, color: Colors.white)),
          title: Text(u.name),
          subtitle: Text(u.email, textDirection: TextDirection.ltr),
        ),
        if (!u.isCitizen)
          Padding(padding: const EdgeInsets.symmetric(vertical: 8), child: Text(tr('pro_web_only'), style: const TextStyle(color: Brand.muted)))
        else
          Padding(padding: const EdgeInsets.symmetric(horizontal: 16), child: Text(tr('account_role_citizen'))),
        const Divider(height: 32),
        ListTile(
          leading: const Icon(Icons.translate),
          title: Text(tr('language')),
          trailing: Text(tr('lang_other')),
          onTap: () => app.setLang(app.lang == 'fr' ? 'ar' : 'fr'),
        ),
        ListTile(
          key: const Key('logout'),
          leading: const Icon(Icons.logout),
          title: Text(tr('logout')),
          onTap: () => app.logout(),
        ),
        const Divider(height: 32),
        Text(tr('privacy_note'), style: const TextStyle(color: Brand.muted, fontSize: 12.5)),
        const SizedBox(height: 6),
        Text(tr('beta_notice'), style: const TextStyle(color: Brand.muted, fontSize: 12.5)),
        const SizedBox(height: 6),
        Text(tr('osm_credit'), style: const TextStyle(color: Brand.muted, fontSize: 12.5)),
      ],
    );
  }
}
