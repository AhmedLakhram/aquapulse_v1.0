import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../api.dart';
import '../app_state.dart';
import '../config.dart';
import '../i18n.dart';
import '../models.dart';
import '../risk.dart';
import '../theme.dart';
import 'incident_sheet.dart' show formatDate, showIncidentSheet;

/// Pages d'information du site, dans l'application : interruptions programmées, Électricité & STEG,
/// Eau & SONEDE, EcoAlert AI (météo et indice de risque), Green Impact, À propos.
class InfoMenu extends StatelessWidget {
  const InfoMenu({super.key});

  @override
  Widget build(BuildContext context) {
    void go(Widget w) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => w));
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Padding(padding: const EdgeInsets.fromLTRB(16, 8, 16, 4), child: Text(tr('info_title'), style: Theme.of(context).textTheme.titleSmall)),
      ListTile(key: const Key('info_sched'), leading: const Icon(Icons.event_note), title: Text(tr('sched_title')), onTap: () => go(const ScheduledScreen())),
      ListTile(key: const Key('info_elec'), leading: const Icon(Icons.bolt, color: Brand.amber), title: Text(tr('sector_elec')), onTap: () => go(const SectorScreen(net: 'elec'))),
      ListTile(key: const Key('info_water'), leading: const Icon(Icons.water_drop, color: Brand.teal), title: Text(tr('sector_water')), onTap: () => go(const SectorScreen(net: 'water'))),
      ListTile(key: const Key('info_ai'), leading: const Icon(Icons.insights, color: Brand.ai), title: Text(tr('ai_title')), onTap: () => go(const AiScreen())),
      ListTile(key: const Key('info_green'), leading: const Icon(Icons.eco, color: Color(0xFF2E9E5B)), title: Text(tr('green_title')), onTap: () => go(const GreenScreen())),
      ListTile(key: const Key('info_about'), leading: const Icon(Icons.info_outline), title: Text(tr('about_title')), onTap: () => go(const AboutScreen())),
    ]);
  }
}

String hm(int ms) => formatDate(ms).split(' ').last;

/// Liste des gouvernorats (nom + centre), pour les filtres, les formulaires et la météo.
Future<List<Gov>> loadGovs(Api api) async =>
    (await api.governorates()).map((g) => Gov(g['name'] as String, (g['lat'] as num).toDouble(), (g['lng'] as num).toDouble())).toList();

// ---------- Interruptions programmées ----------
class ScheduledScreen extends StatefulWidget {
  const ScheduledScreen({super.key});
  @override
  State<ScheduledScreen> createState() => _ScheduledScreenState();
}

class _ScheduledScreenState extends State<ScheduledScreen> {
  List<dynamic>? items;
  String net = 'all';
  String? gov;
  String? error;
  bool showMap = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => load());
  }

  Future<void> load() async {
    try {
      final l = await AppScope.of(context).api.scheduled();
      if (mounted) setState(() => items = l);
    } on ApiError catch (e) {
      if (mounted) setState(() => error = e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final all = items ?? const [];
    final govs = {for (final s in all) s['gov'] as String}.toList()..sort();
    final shown = all.where((s) => (net == 'all' || s['net'] == net) && (gov == null || s['gov'] == gov)).toList();
    return Scaffold(
      appBar: AppBar(title: Text(tr('sched_title')), actions: [
        IconButton(tooltip: tr('tab_map'), icon: Icon(showMap ? Icons.list : Icons.map_outlined), onPressed: () => setState(() => showMap = !showMap)),
      ]),
      body: Column(children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(12, 10, 12, 4),
          child: Row(children: [
            Expanded(
              child: SegmentedButton<String>(
                showSelectedIcon: false,
                segments: [
                  ButtonSegment(value: 'all', label: Text(tr('all'))),
                  ButtonSegment(value: 'elec', icon: const Icon(Icons.bolt, size: 18)),
                  ButtonSegment(value: 'water', icon: const Icon(Icons.water_drop, size: 18)),
                ],
                selected: {net},
                onSelectionChanged: (s) => setState(() => net = s.first),
              ),
            ),
            const SizedBox(width: 8),
            DropdownButton<String?>(
              value: gov,
              hint: Text(tr('all_govs')),
              items: [DropdownMenuItem<String?>(value: null, child: Text(tr('all_govs'))), for (final g in govs) DropdownMenuItem(value: g, child: Text(g))],
              onChanged: (v) => setState(() => gov = v),
            ),
          ]),
        ),
        if (error != null) Padding(padding: const EdgeInsets.all(12), child: Text(error!, style: const TextStyle(color: Color(0xFFB3261E)))),
        if (items == null && error == null) const Expanded(child: Center(child: CircularProgressIndicator())),
        if (items != null && showMap)
          Expanded(
            child: FlutterMap(
              options: const MapOptions(initialCenter: LatLng(34.2, 9.6), initialZoom: 6),
              children: [
                TileLayer(urlTemplate: Config.tileUrl, userAgentPackageName: Config.userAgent),
                MarkerLayer(markers: [
                  for (final s in shown)
                    Marker(
                      point: LatLng((s['lat'] as num).toDouble(), (s['lng'] as num).toDouble()),
                      child: Tooltip(message: '${s['place']} · ${s['why']}', child: Icon(Icons.event_busy, color: Brand.net(s['net'] as String), size: 30)),
                    ),
                ]),
                RichAttributionWidget(attributions: [TextSourceAttribution(tr('osm_credit'))]),
              ],
            ),
          ),
        if (items != null && !showMap)
          Expanded(
            child: RefreshIndicator(
              onRefresh: load,
              child: shown.isEmpty
                  ? ListView(children: [Padding(padding: const EdgeInsets.all(32), child: Center(child: Text(tr('sched_empty'))))])
                  : ListView.separated(
                      itemCount: shown.length,
                      separatorBuilder: (_, _) => const Divider(height: 1),
                      itemBuilder: (_, k) {
                        final s = shown[k];
                        final start = s['starts_at'] as int, end = s['ends_at'] as int;
                        final hours = ((end - start) / 3600000).round();
                        return ListTile(
                          leading: Icon(s['net'] == 'elec' ? Icons.bolt : Icons.water_drop, color: Brand.net(s['net'] as String)),
                          title: Text('${s['place']}, ${s['gov']}'),
                          subtitle: Text('${formatDate(start)} → ${hm(end)} · ${tr('hours_n', {'n': '$hours'})}\n${s['why']} · ${tr(s['net'] == 'elec' ? 'org_steg' : 'org_sonede')}'),
                          isThreeLine: true,
                        );
                      },
                    ),
            ),
          ),
      ]),
    );
  }
}

// ---------- Électricité & STEG / Eau & SONEDE ----------
class SectorScreen extends StatefulWidget {
  const SectorScreen({super.key, required this.net});
  final String net;
  @override
  State<SectorScreen> createState() => _SectorScreenState();
}

class _SectorScreenState extends State<SectorScreen> {
  List<Incident>? incidents;
  List<dynamic> sched = [];
  List<Risk>? risks;
  bool weatherOk = true;
  String? error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => load());
  }

  Future<void> load() async {
    final api = AppScope.of(context).api;
    try {
      final inc = await api.incidents();
      final s = await api.scheduled();
      if (!mounted) return;
      setState(() {
        incidents = inc;
        sched = s.where((x) => x['net'] == widget.net).toList();
      });
      final govs = await loadGovs(api);
      final wx = await fetchWeather(govs);
      if (!mounted) return;
      setState(() {
        weatherOk = wx != null;
        risks = [for (final g in govs) assess(g.name, widget.net, wx?[g.name], inc)]..sort((a, b) => b.score.compareTo(a.score));
      });
    } on ApiError catch (e) {
      if (mounted) setState(() => error = e.message);
    }
  }

  Widget _kpi(String label, int n, Color c) => Expanded(
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(10),
            child: Column(children: [
              Text('$n', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: c)),
              Text(label, textAlign: TextAlign.center, style: const TextStyle(fontSize: 12, color: Brand.muted)),
            ]),
          ),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final net = widget.net;
    final act = (incidents ?? const <Incident>[]).where((i) => i.net == net && i.isOpen).toList();
    const rank = {'high': 3, 'mid': 2, 'low': 1};
    final top = [...act]..sort((a, b) => rank[b.level]!.compareTo(rank[a.level]!) != 0 ? rank[b.level]!.compareTo(rank[a.level]!) : b.createdAt.compareTo(a.createdAt));
    final byGov = <String, List<Incident>>{};
    for (final i in act) {
      byGov.putIfAbsent(i.gov, () => []).add(i);
    }
    final govRows = byGov.entries.toList()..sort((a, b) => b.value.length.compareTo(a.value.length));
    final tips = net == 'elec' ? ['tip_e1', 'tip_e2', 'tip_e3', 'tip_e4'] : ['tip_w1', 'tip_w2', 'tip_w3', 'tip_w4'];
    Widget title(String k) => Padding(padding: const EdgeInsets.only(top: 18, bottom: 6), child: Text(tr(k), style: Theme.of(context).textTheme.titleMedium));
    return Scaffold(
      appBar: AppBar(title: Text(tr(net == 'elec' ? 'sector_elec' : 'sector_water'))),
      body: RefreshIndicator(
        onRefresh: load,
        child: ListView(padding: const EdgeInsets.all(12), children: [
          if (error != null) Text(error!, style: const TextStyle(color: Color(0xFFB3261E))),
          if (incidents == null && error == null) const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator())),
          Row(children: [
            _kpi(tr('k_active'), act.length, Brand.net(net)),
            _kpi(tr('level_high'), act.where((i) => i.level == 'high').length, Brand.level('high')),
            _kpi(tr('k_people'), act.fold(0, (s, i) => s + i.users), Brand.navy),
            _kpi(tr('k_sched'), sched.length, const Color(0xFF3B7BD6)),
          ]),
          title('priority_incidents'),
          if (top.isEmpty) Text(tr('no_active_net'), style: const TextStyle(color: Brand.muted)),
          for (final i in top.take(8))
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Icon(net == 'elec' ? Icons.bolt : Icons.water_drop, color: Brand.level(i.level)),
              title: Text(i.kindLabel),
              subtitle: Text('${i.delegation ?? i.place}, ${i.gov} · ${ago(i.createdAt)} · ${i.stateLabel}'),
              onTap: () => showIncidentSheet(context, i),
            ),
          title('sched_title'),
          if (sched.isEmpty) Text(tr('sched_empty'), style: const TextStyle(color: Brand.muted)),
          for (final s in sched.take(5))
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.event_note),
              title: Text('${s['place']}, ${s['gov']}'),
              subtitle: Text('${formatDate(s['starts_at'] as int)} → ${hm(s['ends_at'] as int)}\n${s['why']}'),
              isThreeLine: true,
            ),
          title('by_gov'),
          if (govRows.isEmpty) Text(tr('no_active_net'), style: const TextStyle(color: Brand.muted)),
          for (final e in govRows)
            ListTile(
              dense: true,
              contentPadding: EdgeInsets.zero,
              title: Text(e.key, style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: Text(tr('gov_row', {
                'n': '${e.value.length}',
                'u': '${e.value.fold(0, (s, i) => s + i.users)}',
                'h': '${e.value.where((i) => i.level == 'high').length}',
              })),
            ),
          title('risk_today'),
          if (risks == null) const LinearProgressIndicator(),
          if (risks != null) ...[
            for (final r in risks!.take(6)) RiskTile(r),
            Text(tr(weatherOk ? 'wx_source' : 'wx_unavailable'), style: const TextStyle(color: Brand.muted, fontSize: 12.5)),
          ],
          title('tips_title'),
          for (final k in tips)
            ListTile(contentPadding: EdgeInsets.zero, title: Text(tr('${k}_t')), subtitle: Text(tr('${k}_d'))),
        ]),
      ),
    );
  }
}

class RiskTile extends StatelessWidget {
  const RiskTile(this.r, {super.key, this.showNet = false});
  final Risk r;
  final bool showNet;

  @override
  Widget build(BuildContext context) {
    final c = Brand.level(r.level);
    return ExpansionTile(
      tilePadding: EdgeInsets.zero,
      leading: showNet ? Icon(r.net == 'elec' ? Icons.bolt : Icons.water_drop, color: Brand.net(r.net)) : null,
      title: Row(children: [
        Expanded(child: Text(r.gov, style: const TextStyle(fontWeight: FontWeight.w700))),
        Text('${r.score}/100', style: TextStyle(color: c, fontWeight: FontWeight.w800)),
      ]),
      subtitle: Padding(
        padding: const EdgeInsets.only(top: 4),
        child: ClipRRect(borderRadius: BorderRadius.circular(4), child: LinearProgressIndicator(value: r.score / 100, color: c, minHeight: 6)),
      ),
      children: [
        if (r.factors.isEmpty) ListTile(dense: true, title: Text(tr('no_factor'))),
        for (final f in r.factors) ListTile(dense: true, title: Text(f.detail), trailing: Text('+${f.pts}')),
      ],
    );
  }
}

// ---------- EcoAlert AI ----------
class AiScreen extends StatefulWidget {
  const AiScreen({super.key});
  @override
  State<AiScreen> createState() => _AiScreenState();
}

class _AiScreenState extends State<AiScreen> {
  List<Risk>? risks;
  Map<String, Weather>? wx;
  List<Gov> govs = [];
  String net = 'elec';
  bool loaded = false;
  String? error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => load());
  }

  Future<void> load() async {
    final api = AppScope.of(context).api;
    try {
      final inc = await api.incidents();
      govs = await loadGovs(api);
      final w = await fetchWeather(govs);
      if (!mounted) return;
      setState(() {
        wx = w;
        loaded = true;
        risks = [for (final g in govs) for (final n in ['elec', 'water']) assess(g.name, n, w?[g.name], inc)];
      });
    } on ApiError catch (e) {
      if (mounted) setState(() => error = e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final shown = (risks ?? const <Risk>[]).where((r) => r.net == net).toList()..sort((a, b) => b.score.compareTo(a.score));
    Widget title(String k) => Padding(padding: const EdgeInsets.only(top: 18, bottom: 6), child: Text(tr(k), style: Theme.of(context).textTheme.titleMedium));
    return Scaffold(
      appBar: AppBar(title: Text(tr('ai_title'))),
      body: RefreshIndicator(
        onRefresh: load,
        child: ListView(padding: const EdgeInsets.all(12), children: [
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(color: const Color(0xFFF3EFFC), borderRadius: BorderRadius.circular(10)),
            child: Text(tr('ai_warning_long'), style: const TextStyle(color: Color(0xFF45288F))),
          ),
          if (error != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(error!, style: const TextStyle(color: Color(0xFFB3261E)))),
          title('risk_by_gov'),
          SegmentedButton<String>(
            showSelectedIcon: false,
            segments: [
              ButtonSegment(value: 'elec', icon: const Icon(Icons.bolt, size: 18), label: Text(tr('elec'))),
              ButtonSegment(value: 'water', icon: const Icon(Icons.water_drop, size: 18), label: Text(tr('water'))),
            ],
            selected: {net},
            onSelectionChanged: (s) => setState(() => net = s.first),
          ),
          if (!loaded && error == null) const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator())),
          for (final r in shown) RiskTile(r),
          if (loaded) Text(tr(wx != null ? 'wx_source' : 'wx_unavailable'), style: const TextStyle(color: Brand.muted, fontSize: 12.5)),
          if (wx != null) ...[
            title('wx_today'),
            for (final g in govs)
              if (wx![g.name] != null)
                ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  title: Text(g.name),
                  subtitle: Text(tr('wx_line', {
                    'max': _r(wx![g.name]!.tmax), 'min': _r(wx![g.name]!.tmin),
                    'g': _r(wx![g.name]!.gust), 'r': _r(wx![g.name]!.rain),
                  })),
                ),
          ],
          title('ai_method'),
          Text(tr('ai_method_elec')),
          const SizedBox(height: 8),
          Text(tr('ai_method_water')),
          const SizedBox(height: 8),
          Text(tr('ai_method_field')),
          const SizedBox(height: 24),
        ]),
      ),
    );
  }
}

String _r(double? v) => v == null ? '—' : '${v.round()}';

// ---------- Green Impact ----------
class GreenScreen extends StatefulWidget {
  const GreenScreen({super.key});
  @override
  State<GreenScreen> createState() => _GreenScreenState();
}

class _GreenScreenState extends State<GreenScreen> {
  int days = 90;
  Map<String, dynamic>? d;
  String? error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => load());
  }

  Future<void> load() async {
    try {
      final r = await AppScope.of(context).api.green(days);
      if (mounted) setState(() => d = r);
    } on ApiError catch (e) {
      if (mounted) setState(() => error = e.message);
    }
  }

  String _h(num? h) => h == null ? '—' : h < 48 ? tr('hours_n', {'n': h.toStringAsFixed(1)}) : tr('days_n', {'n': (h / 24).toStringAsFixed(1)});

  Widget _net(String key, Map n, String note) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Padding(padding: const EdgeInsets.only(top: 18, bottom: 6), child: Text(tr(key), style: Theme.of(context).textTheme.titleMedium)),
        Wrap(spacing: 8, runSpacing: 8, children: [
          _fig('${n['incidents']}', tr('g_incidents')),
          _fig('${n['resolved']}', tr('g_resolved')),
          _fig(n['resolution_rate'] == null ? '—' : '${((n['resolution_rate'] as num) * 100).round()} %', tr('g_rate')),
          _fig(_h(n['repair_hours']['median'] as num?), tr('g_median')),
          _fig(_h(n['repair_hours']['p90'] as num?), tr('g_p90')),
        ]),
        Container(
          margin: const EdgeInsets.only(top: 10),
          padding: const EdgeInsets.all(10),
          decoration: BoxDecoration(border: Border.all(color: const Color(0xFFB9C6D3)), borderRadius: BorderRadius.circular(10)),
          child: Text(note, style: const TextStyle(color: Brand.muted)),
        ),
        for (final g in (n['by_gov'] as List))
          ListTile(
            dense: true,
            contentPadding: EdgeInsets.zero,
            title: Text('${g['gov']}'),
            trailing: Text(tr('g_gov_row', {'t': '${g['total']}', 'r': '${g['resolved']}', 'o': '${g['open']}'})),
          ),
      ]);

  Widget _fig(String v, String label) => SizedBox(
        width: 150,
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(10),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(v, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: Brand.navy)),
              Text(label, style: const TextStyle(fontSize: 12, color: Brand.muted)),
            ]),
          ),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final r = d;
    return Scaffold(
      appBar: AppBar(title: Text(tr('green_title'))),
      body: RefreshIndicator(
        onRefresh: load,
        child: ListView(padding: const EdgeInsets.all(12), children: [
          Text(tr('green_lead')),
          const SizedBox(height: 10),
          SegmentedButton<int>(
            showSelectedIcon: false,
            segments: [
              ButtonSegment(value: 30, label: Text(tr('d30'))),
              ButtonSegment(value: 90, label: Text(tr('d90'))),
              ButtonSegment(value: 365, label: Text(tr('d365'))),
            ],
            selected: {days},
            onSelectionChanged: (s) {
              setState(() => days = s.first);
              load();
            },
          ),
          if (error != null) Text(error!, style: const TextStyle(color: Color(0xFFB3261E))),
          if (r == null && error == null) const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator())),
          if (r != null) ...[
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: Wrap(spacing: 8, runSpacing: 8, children: [
                _fig('${r['water']['leaks']['reported']}', tr('g_leaks')),
                _fig('${r['water']['leaks']['resolved']}', tr('g_leaks_fixed')),
                _fig('${r['elec']['resolved']}', tr('g_elec_fixed')),
                _fig('${(r['water']['citizen_reports'] as num) + (r['elec']['citizen_reports'] as num)}', tr('g_reports')),
              ]),
            ),
            _net('green_water', r['water'] as Map, tr('g_water_note')),
            _net('green_elec', r['elec'] as Map, tr('g_elec_note')),
            Padding(padding: const EdgeInsets.only(top: 18, bottom: 6), child: Text(tr('ai_method'), style: Theme.of(context).textTheme.titleMedium)),
            Text(tr('green_method')),
            const SizedBox(height: 24),
          ],
        ]),
      ),
    );
  }
}

// ---------- À propos ----------
class AboutScreen extends StatelessWidget {
  const AboutScreen({super.key});

  @override
  Widget build(BuildContext context) {
    Widget title(String k) => Padding(padding: const EdgeInsets.only(top: 18, bottom: 6), child: Text(tr(k), style: Theme.of(context).textTheme.titleMedium));
    Widget p(String k) => Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(tr(k)));
    return Scaffold(
      appBar: AppBar(title: Text(tr('about_title'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Text(tr('about_lead'), style: Theme.of(context).textTheme.titleMedium),
        title('about_mission_t'), p('about_mission'),
        title('about_natures_t'),
        for (final k in ['official', 'confirmed', 'citizen', 'ai'])
          ListTile(contentPadding: EdgeInsets.zero, title: Text(tr('src_$k')), subtitle: Text(tr('nature_$k'))),
        title('about_roles_t'), p('about_role_citizen'), p('about_role_agent'), p('about_role_admin'),
        title('about_faq_t'),
        for (final k in ['faq1', 'faq2', 'faq3', 'faq4'])
          ExpansionTile(tilePadding: EdgeInsets.zero, title: Text(tr('${k}_q')), children: [Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(tr('${k}_a')))]),
        title('about_limits_t'),
        for (final k in ['lim1', 'lim2', 'lim3', 'lim4']) p(k),
        const SizedBox(height: 24),
      ]),
    );
  }
}
