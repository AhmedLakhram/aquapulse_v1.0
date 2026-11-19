import 'package:material_ui/material_ui.dart';

import '../api.dart';
import '../app_state.dart';
import '../i18n.dart';
import '../live.dart';
import '../models.dart';
import '../theme.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';

import '../config.dart';
import 'admin_screen.dart';
import 'agent_forms.dart';
import 'agent_incident_screen.dart';
import 'home_screen.dart' show AccountTab;

/// Espace agent (STEG, SONEDE, administrateur) : incidents du réseau et du périmètre, anomalies, compte.
/// Mêmes droits que l'espace agent du site : le serveur vérifie le réseau et le périmètre à chaque action.
class AgentHomeScreen extends StatefulWidget {
  const AgentHomeScreen({super.key});
  @override
  State<AgentHomeScreen> createState() => _AgentHomeScreenState();
}

const _filters = {
  'todo': {'reported', 'verifying'},
  'doing': {'accepted', 'assigned', 'in_progress'},
  'done': {'resolved'},
  'rejected': {'rejected'},
};

class _AgentHomeScreenState extends State<AgentHomeScreen> {
  int tab = 0;
  String filter = 'todo';
  bool mapAll = false;
  final search = TextEditingController();
  List<Incident> all = [];
  Map<String, dynamic>? anomalies;
  bool loading = true;
  String? error;
  Live? live;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      reload();
      live = Live(AppScope.of(context).api, onEvent: (m) {
        if (m['type'] != 'notification') reload(silent: true);
      })
        ..start();
    });
  }

  @override
  void dispose() {
    search.dispose();
    live?.stop();
    super.dispose();
  }

  Future<void> reload({bool silent = false}) async {
    final api = AppScope.of(context).api;
    if (!silent) setState(() => loading = true);
    try {
      final list = (await api.agentIncidents()).where((i) => !i.isForecast).toList();
      final ano = await api.anomalies();
      if (!mounted) return;
      setState(() {
        all = list;
        anomalies = ano;
        error = null;
      });
    } on ApiError catch (e) {
      if (mounted && !silent) setState(() => error = e.message);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  List<Incident> get visible {
    final q = search.text.trim().toLowerCase();
    final l = (filter == 'all' ? [...all] : all.where((i) => _filters[filter]!.contains(i.state)))
        .where((i) => q.isEmpty || '${i.kind} ${i.place} ${i.gov} ${i.delegation ?? ''} ${i.desc} #${i.id}'.toLowerCase().contains(q))
        .toList();
    // à traiter : les plus signalés d'abord ; sinon les plus récemment modifiés
    l.sort((a, b) => filter == 'todo'
        ? (b.users.compareTo(a.users) != 0 ? b.users.compareTo(a.users) : b.createdAt.compareTo(a.createdAt))
        : (b.updatedAt ?? b.createdAt).compareTo(a.updatedAt ?? a.createdAt));
    return l;
  }

  Future<void> open(Incident i) async {
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => AgentIncidentScreen(incident: i)));
    reload(silent: true);
  }

  @override
  Widget build(BuildContext context) {
    final u = AppScope.of(context).api.user!;
    final nAno = (anomalies?['anomalies'] as List?)?.length ?? 0;
    final admin = u.role == 'admin';
    final pages = [_list(), _map(), _anomalies(), if (admin) const AdminTab(), const AccountTab()];
    return Scaffold(
      appBar: AppBar(
        title: Text('${tr('app_name')} · ${tr('role_${u.role}')}'),
        actions: [
          if (loading)
            const Padding(padding: EdgeInsets.all(16), child: SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))),
        ],
      ),
      body: IndexedStack(index: tab, children: pages),
      floatingActionButton: tab <= 1
          ? FloatingActionButton(
              key: const Key('agent_add'),
              tooltip: tr('publish_incident'),
              backgroundColor: Brand.red,
              foregroundColor: Colors.white,
              onPressed: _add,
              child: const Icon(Icons.add),
            )
          : null,
      bottomNavigationBar: NavigationBar(
        selectedIndex: tab,
        onDestinationSelected: (i) => setState(() => tab = i),
        destinations: [
          NavigationDestination(icon: const Icon(Icons.assignment_outlined), label: tr('tab_incidents')),
          NavigationDestination(icon: const Icon(Icons.map_outlined), label: tr('tab_map')),
          NavigationDestination(
            icon: Badge(isLabelVisible: nAno > 0, label: Text('$nAno'), child: const Icon(Icons.insights_outlined)),
            label: tr('tab_anomalies'),
          ),
          if (admin) NavigationDestination(icon: const Icon(Icons.admin_panel_settings_outlined), label: tr('tab_admin')),
          NavigationDestination(icon: const Icon(Icons.person_outline), label: tr('tab_account')),
        ],
      ),
    );
  }

  Future<void> _add() async {
    final choice = await showModalBottomSheet<String>(
      context: context,
      builder: (ctx) => SafeArea(
        child: Wrap(children: [
          ListTile(key: const Key('add_incident'), leading: const Icon(Icons.campaign), title: Text(tr('publish_incident')), onTap: () => Navigator.pop(ctx, 'inc')),
          ListTile(key: const Key('add_sched'), leading: const Icon(Icons.event_note), title: Text(tr('schedule_title')), onTap: () => Navigator.pop(ctx, 'sch')),
        ]),
      ),
    );
    if (choice == null || !mounted) return;
    final done = await Navigator.of(context).push<bool>(
        MaterialPageRoute(builder: (_) => choice == 'inc' ? const PublishIncidentScreen() : const ScheduleScreen()));
    if (done == true) reload(silent: true);
  }

  /// Carte : tous les incidents du périmètre (ouverts par défaut), indépendamment du filtre de la liste.
  Widget _map() {
    final shown = all.where((i) => mapAll || i.isOpen).toList();
    return Stack(children: [
      _mapView(shown),
      PositionedDirectional(
        top: 10,
        start: 10,
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(4),
            child: SegmentedButton<bool>(
              showSelectedIcon: false,
              segments: [
                ButtonSegment(value: false, label: Text('${tr('map_open')} (${all.where((i) => i.isOpen).length})')),
                ButtonSegment(value: true, label: Text('${tr('f_all')} (${all.length})')),
              ],
              selected: {mapAll},
              onSelectionChanged: (v) => setState(() => mapAll = v.first),
            ),
          ),
        ),
      ),
    ]);
  }

  Widget _mapView(List<Incident> shown) {
    return FlutterMap(
      options: const MapOptions(initialCenter: LatLng(34.2, 9.6), initialZoom: 6, interactionOptions: InteractionOptions(flags: InteractiveFlag.all & ~InteractiveFlag.rotate)),
      children: [
        TileLayer(urlTemplate: Config.tileUrl, userAgentPackageName: Config.userAgent),
        MarkerLayer(markers: [
          for (final i in shown)
            Marker(
              point: LatLng(i.lat, i.lng),
              width: 34,
              height: 34,
              child: GestureDetector(
                key: Key('marker_${i.id}'),
                onTap: () => open(i),
                child: Container(
                  decoration: BoxDecoration(shape: BoxShape.circle, color: Brand.net(i.net), border: Border.all(color: Brand.state(i.state), width: 3)),
                  child: Icon(i.net == 'elec' ? Icons.bolt : Icons.water_drop, size: 16, color: Colors.white),
                ),
              ),
            ),
        ]),
        RichAttributionWidget(attributions: [TextSourceAttribution(tr('osm_credit'))]),
      ],
    );
  }

  Widget _list() {
    final items = visible;
    return Column(children: [
      SizedBox(
        height: 52,
        child: ListView(scrollDirection: Axis.horizontal, padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8), children: [
          for (final f in [..._filters.keys, 'all'])
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 4),
              child: ChoiceChip(
                key: Key('filter_$f'),
                label: Text('${tr('f_$f')} (${f == 'all' ? all.length : all.where((i) => _filters[f]!.contains(i.state)).length})'),
                selected: filter == f,
                onSelected: (_) => setState(() => filter = f),
              ),
            ),
        ]),
      ),
      Padding(
        padding: const EdgeInsets.fromLTRB(12, 0, 12, 6),
        child: TextField(
          key: const Key('agent_search'),
          controller: search,
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(isDense: true, prefixIcon: const Icon(Icons.search), hintText: tr('search_hint')),
        ),
      ),
      if (error != null) Padding(padding: const EdgeInsets.all(12), child: Text(error!, style: const TextStyle(color: Color(0xFFB3261E)))),
      Expanded(
        child: RefreshIndicator(
          onRefresh: reload,
          child: items.isEmpty
              ? ListView(children: [Padding(padding: const EdgeInsets.all(32), child: Center(child: Text(tr('agent_empty'))))])
              : ListView.separated(
                  itemCount: items.length,
                  separatorBuilder: (_, _) => const Divider(height: 1),
                  itemBuilder: (_, k) {
                    final i = items[k];
                    return ListTile(
                      key: Key('agent_inc_${i.id}'),
                      leading: CircleAvatar(backgroundColor: Brand.net(i.net),
                          child: Icon(i.net == 'elec' ? Icons.bolt : Icons.water_drop, color: Colors.white)),
                      title: Text(i.kindLabel),
                      subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text('${i.delegation ?? i.place}, ${i.gov} · ${ago(i.createdAt)}'),
                        const SizedBox(height: 4),
                        Wrap(spacing: 6, children: [
                          Tag(i.stateLabel, Brand.state(i.state)),
                          Tag(i.levelLabel, Brand.level(i.level)),
                          if (i.src == 'citizen') Tag('${i.users} ${tr('people')}', Brand.muted),
                        ]),
                      ]),
                      isThreeLine: true,
                      onTap: () => open(i),
                    );
                  },
                ),
        ),
      ),
    ]);
  }

  String _anoText(Map a) {
    String n(Object? x) => x is num ? (x % 1 == 0 ? '${x.toInt()}' : x.toStringAsFixed(1)) : '$x';
    return switch (a['type']) {
      'surge' => tr('ano_surge_text', {
          'n': n(a['count']), 'gov': '${a['gov']}', 'b': n(a['baseline']),
          'p': (a['p'] as num) < 0.001 ? '< 0.1' : ((a['p'] as num) * 100).toStringAsFixed(1)}),
      'repeat' => tr('ano_repeat_text', {'n': n(a['count']), 'd': '${a['delegation']}', 'gov': '${a['gov']}'}),
      'cluster' => tr('ano_cluster_text', {'n': n(a['count']), 'where': '${a['delegation'] ?? a['gov']}'}),
      'rejections' => tr('ano_rejections_text', {'n': n(a['count']), 'total': n(a['total']), 'gov': '${a['gov']}'}),
      _ => '${a['explanation']}',
    };
  }

  Widget _anomalies() {
    final r = anomalies;
    final list = (r?['anomalies'] as List?) ?? const [];
    return RefreshIndicator(
      onRefresh: reload,
      child: ListView(padding: const EdgeInsets.all(12), children: [
        if (r != null && r['surge_ready'] != true)
          Padding(padding: const EdgeInsets.only(bottom: 8),
              child: Text(tr('surge_waiting', {'n': '${r['history_days']}'}), style: const TextStyle(color: Brand.muted))),
        if (r != null && list.isEmpty) Padding(padding: const EdgeInsets.all(24), child: Center(child: Text(tr('anomalies_empty')))),
        for (final a in list)
          Card(
            key: Key('ano_${a['type']}_${a['gov']}'),
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(10),
              side: BorderSide(color: a['severity'] == 'high' ? const Color(0xFFD6342C) : const Color(0xFFF08A00), width: 1.5),
            ),
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  Icon(a['net'] == 'elec' ? Icons.bolt : Icons.water_drop, color: Brand.net(a['net'] as String), size: 18),
                  const SizedBox(width: 6),
                  Expanded(child: Text(tr('ano_${a['type']}'), style: const TextStyle(fontWeight: FontWeight.w700))),
                ]),
                const SizedBox(height: 6),
                Text(_anoText(a as Map)),
                const SizedBox(height: 6),
                Wrap(spacing: 6, runSpacing: 4, children: [
                  for (final id in (a['incident_ids'] as List).take(12))
                    if (all.any((i) => i.id == id))
                      ActionChip(label: Text('#$id'), onPressed: () => open(all.firstWhere((i) => i.id == id))),
                ]),
              ]),
            ),
          ),
        if (r != null) ...[
          const SizedBox(height: 8),
          ExpansionTile(
            title: Text(tr('rules')),
            children: [
              for (final x in (r['rules'] as List))
                ListTile(dense: true, title: Text(tr('ano_${x['id']}')), subtitle: Text(tr('rule_${x['id']}'))),
            ],
          ),
        ],
      ]),
    );
  }
}
