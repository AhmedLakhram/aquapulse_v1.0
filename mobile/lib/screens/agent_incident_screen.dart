import 'dart:typed_data';

import 'package:flutter_map/flutter_map.dart';
import 'package:image_picker/image_picker.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../api.dart';
import '../app_state.dart';
import '../config.dart';
import '../i18n.dart';
import '../models.dart';
import '../theme.dart';
import 'incident_sheet.dart' show formatDate;

const _noteRequired = {'rejected', 'resolved'};
const _reopen = {'resolved>in_progress', 'rejected>reported'};

/// Libellé du bouton selon l'état visé (et l'état de départ pour les retours en arrière), comme le site.
String goLabel(String from, String to) => switch (to) {
      'accepted' when from == 'assigned' => tr('go_unassign'),
      'assigned' when from == 'in_progress' => tr('go_back_assigned'),
      'in_progress' when from == 'resolved' => tr('go_reopen'),
      _ => tr('go_$to'),
    };

/// Fiche d'un incident pour un agent : position exacte, changement d'état (note obligatoire pour un rejet,
/// une résolution ou une réouverture), intervention, messages internes ou publics, photos, historique.
class AgentIncidentScreen extends StatefulWidget {
  const AgentIncidentScreen({super.key, required this.incident});
  final Incident incident;
  @override
  State<AgentIncidentScreen> createState() => _AgentIncidentScreenState();
}

class _AgentIncidentScreenState extends State<AgentIncidentScreen> {
  late Incident inc = widget.incident;
  Map<String, dynamic>? history;
  List<dynamic> comments = [], photos = [], interventions = [];
  final Map<String, Uint8List> _bytes = {};
  final text = TextEditingController();
  bool internal = true, photoPublic = true, busy = false;
  String? error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => load());
  }

  @override
  void dispose() {
    text.dispose();
    super.dispose();
  }

  Api get api => AppScope.of(context).api;

  Future<void> load() async {
    try {
      final list = await api.agentIncidents();
      final fresh = list.where((x) => x.id == inc.id);
      final h = await api.history(inc.id);
      final c = await api.comments(inc.id);
      final p = await api.attachments(inc.id);
      final iv = await api.interventions(inc.id);
      for (final a in p) {
        final url = a['url'] as String;
        if (!_bytes.containsKey(url)) _bytes[url] = await api.photoBytes(url);
      }
      if (!mounted) return;
      setState(() {
        if (fresh.isNotEmpty) inc = fresh.first;
        history = h;
        comments = c;
        photos = p;
        interventions = iv;
        error = null;
      });
    } on ApiError catch (e) {
      if (mounted) setState(() => error = e.message);
    }
  }

  Future<void> _run(Future<void> Function() action, String done) async {
    setState(() => busy = true);
    try {
      await action();
      if (mounted) showMessage(context, done);
      await load();
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _transition(String to) async {
    final required = _noteRequired.contains(to) || _reopen.contains('${inc.state}>$to');
    final label = to == 'resolved'
        ? tr('note_resolved')
        : to == 'rejected'
            ? tr('note_rejected')
            : required
                ? tr('note_reopen')
                : tr('note_optional');
    final note = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, set) => AlertDialog(
          title: Text(goLabel(inc.state, to)),
          content: TextField(
            key: const Key('transition_note'),
            controller: note,
            maxLines: 4,
            maxLength: 1000,
            onChanged: (_) => set(() {}),
            decoration: InputDecoration(labelText: label, helperText: required ? tr('note_min') : null),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('cancel'))),
            FilledButton(
              key: const Key('transition_ok'),
              style: FilledButton.styleFrom(minimumSize: const Size(0, 40)),
              onPressed: required && note.text.trim().length < 5 ? null : () => Navigator.pop(ctx, true),
              child: Text(tr('confirm')),
            ),
          ],
        ),
      ),
    );
    if (ok != true) return;
    await _run(() async => inc = await api.transition(inc.id, to, note.text.trim()), tr('state_changed'));
  }

  Future<void> _newIntervention() async {
    List<dynamic> teams;
    try {
      teams = await api.teams();
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
      return;
    }
    teams = teams.where((t) => t['org'] == (inc.net == 'elec' ? 'steg' : 'sonede')).toList();
    if (!mounted) return;
    if (teams.isEmpty) return showMessage(context, tr('no_team'), error: true);
    int teamId = teams.first['id'] as int;
    DateTime? eta;
    final desc = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, set) => AlertDialog(
          title: Text(tr('create_intervention')),
          content: SingleChildScrollView(
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              DropdownButtonFormField<int>(
                initialValue: teamId,
                decoration: InputDecoration(labelText: tr('team')),
                items: [for (final t in teams) DropdownMenuItem(value: t['id'] as int, child: Text('${t['name']}'))],
                onChanged: (v) => set(() => teamId = v ?? teamId),
              ),
              const SizedBox(height: 12),
              TextField(controller: desc, maxLines: 3, maxLength: 1000, decoration: InputDecoration(labelText: tr('description'))),
              OutlinedButton.icon(
                icon: const Icon(Icons.event),
                label: Text(eta == null ? tr('planned_end') : formatDate(eta!.millisecondsSinceEpoch)),
                onPressed: () async {
                  final now = DateTime.now();
                  final d = await showDatePicker(context: ctx, firstDate: now, lastDate: now.add(const Duration(days: 365)), initialDate: now);
                  if (d == null || !ctx.mounted) return;
                  final t = await showTimePicker(context: ctx, initialTime: TimeOfDay.fromDateTime(now.add(const Duration(hours: 2))));
                  set(() => eta = DateTime(d.year, d.month, d.day, t?.hour ?? 18, t?.minute ?? 0));
                },
              ),
            ]),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('cancel'))),
            FilledButton(
              style: FilledButton.styleFrom(minimumSize: const Size(0, 40)),
              onPressed: () => Navigator.pop(ctx, true),
              child: Text(tr('confirm')),
            ),
          ],
        ),
      ),
    );
    if (ok != true) return;
    await _run(() => api.createIntervention(inc.id, teamId, desc.text.trim(), eta?.millisecondsSinceEpoch), tr('intervention_created'));
  }

  Future<void> _send() async {
    if (text.text.trim().isEmpty) return;
    await _run(() async {
      await api.addComment(inc.id, text.text.trim(), internal: internal);
      text.clear();
    }, tr('message_sent'));
  }

  Future<void> _photo(ImageSource source) async {
    final f = await ImagePicker().pickImage(source: source, maxWidth: 2560, imageQuality: 85);
    if (f == null || !mounted) return;
    final bytes = await f.readAsBytes();
    await _run(() => api.uploadAgentPhoto(inc.id, bytes, f.mimeType ?? 'image/jpeg', forReporters: photoPublic), tr('photo_sent'));
  }

  Widget _row(String label, String value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 3),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          SizedBox(width: 130, child: Text(label, style: const TextStyle(color: Brand.muted))),
          Expanded(child: Text(value, style: const TextStyle(fontWeight: FontWeight.w600))),
        ]),
      );

  Widget _title(String t) => Padding(
        padding: const EdgeInsets.only(top: 18, bottom: 6),
        child: Text(t, style: Theme.of(context).textTheme.titleMedium),
      );

  @override
  Widget build(BuildContext context) {
    final events = (history?['events'] as List?) ?? const [];
    final openIv = interventions.where((v) => v['status'] == 'planned' || v['status'] == 'in_progress').toList();
    final canCreateIv = openIv.isEmpty && {'accepted', 'assigned', 'in_progress'}.contains(inc.state);
    final point = LatLng(inc.lat, inc.lng);
    return Scaffold(
      appBar: AppBar(title: Text('#${inc.id} · ${inc.kindLabel}')),
      body: RefreshIndicator(
        onRefresh: load,
        child: ListView(padding: const EdgeInsets.all(16), children: [
          Wrap(spacing: 6, runSpacing: 4, children: [
            Tag(inc.stateLabel, Brand.state(inc.state)),
            Tag(inc.levelLabel, Brand.level(inc.level)),
            Tag(inc.srcLabel, Brand.muted),
          ]),
          const SizedBox(height: 10),
          _row(tr('position'), '${inc.delegation ?? inc.place}, ${inc.gov}'),
          if (inc.src == 'citizen' || inc.src == 'confirmed') _row(tr('people'), '${inc.users}'),
          _row(tr('published'), formatDate(inc.createdAt)),
          if (inc.etaAt != null) _row(tr('eta_at'), formatDate(inc.etaAt!)),
          if (inc.desc.isNotEmpty)
            Container(
              margin: const EdgeInsets.only(top: 8),
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(color: const Color(0xFFF2F6FA), borderRadius: BorderRadius.circular(8)),
              child: Text(inc.desc),
            ),
          _title(tr('exact_position')),
          ClipRRect(
            borderRadius: BorderRadius.circular(10),
            child: SizedBox(
              height: 170,
              child: FlutterMap(
                options: MapOptions(initialCenter: point, initialZoom: 15, interactionOptions: const InteractionOptions(flags: InteractiveFlag.pinchZoom | InteractiveFlag.drag)),
                children: [
                  TileLayer(urlTemplate: Config.tileUrl, userAgentPackageName: Config.userAgent),
                  MarkerLayer(markers: [Marker(point: point, child: Icon(Icons.location_on, color: Brand.net(inc.net), size: 36))]),
                ],
              ),
            ),
          ),
          Text('${inc.lat.toStringAsFixed(5)}, ${inc.lng.toStringAsFixed(5)} · © OpenStreetMap',
              textDirection: TextDirection.ltr, style: const TextStyle(color: Brand.muted, fontSize: 12)),
          if (error != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(error!, style: const TextStyle(color: Color(0xFFB3261E)))),

          // Changement d'état
          if (inc.next.isNotEmpty) ...[
            _title(tr('status')),
            Wrap(spacing: 8, runSpacing: 8, children: [
              for (final to in inc.next)
                to == 'rejected'
                    ? OutlinedButton(key: Key('go_$to'), onPressed: busy ? null : () => _transition(to), child: Text(goLabel(inc.state, to)))
                    : FilledButton(
                        key: Key('go_$to'),
                        // texte blanc sur bleu nuit (la variante « tonal » donnait un texte sombre sur fond sombre)
                        style: FilledButton.styleFrom(minimumSize: const Size(0, 40), foregroundColor: Colors.white),
                        onPressed: busy ? null : () => _transition(to),
                        child: Text(goLabel(inc.state, to)),
                      ),
            ]),
          ],

          // Intervention
          _title(tr('intervention')),
          if (interventions.isEmpty) Text(tr('no_intervention'), style: const TextStyle(color: Brand.muted)),
          for (final v in interventions)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(10),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    Expanded(child: Text('${v['team'] ?? '—'}', style: const TextStyle(fontWeight: FontWeight.w700))),
                    Text(tr('iv_${v['status']}'), style: const TextStyle(color: Brand.muted)),
                  ]),
                  if (v['lead'] != null) Text('${tr('lead')} : ${v['lead']}'),
                  if (v['eta_at'] != null) Text('${tr('eta_at')} : ${formatDate(v['eta_at'] as int)}'),
                  if ((v['description'] ?? '').toString().isNotEmpty) Text('${v['description']}'),
                  if (v['report'] != null) Text('${tr('report_text')} : ${v['report']}', style: const TextStyle(fontStyle: FontStyle.italic)),
                ]),
              ),
            ),
          if (canCreateIv)
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: OutlinedButton.icon(
                key: const Key('new_intervention'),
                onPressed: busy ? null : _newIntervention,
                icon: const Icon(Icons.engineering),
                label: Text(tr('create_intervention')),
              ),
            ),

          // Messages
          _title(tr('messages')),
          for (final m in comments)
            Container(
              margin: const EdgeInsets.only(bottom: 6),
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: m['internal'] == true ? const Color(0xFFF2F6FA) : const Color(0xFFE7F6EF),
                borderRadius: BorderRadius.circular(8),
              ),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('${m['author'] == 'Citoyen' ? tr('citizen') : m['author']} · ${formatDate(m['created_at'] as int)}'
                    '${m['internal'] == true ? ' · ${tr('internal')}' : ''}',
                    style: const TextStyle(color: Brand.muted, fontSize: 12)),
                Text('${m['body']}'),
              ]),
            ),
          TextField(key: const Key('agent_comment'), controller: text, maxLines: 3, maxLength: 1000, decoration: InputDecoration(labelText: tr('add_info'))),
          SwitchListTile(
            key: const Key('comment_public'),
            contentPadding: EdgeInsets.zero,
            value: !internal,
            onChanged: (v) => setState(() => internal = !v),
            title: Text(internal ? tr('internal_note') : tr('public_message')),
          ),
          FilledButton(onPressed: busy ? null : _send, child: Text(tr('send'))),

          // Photos
          _title(tr('photos')),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final p in photos)
              if (_bytes[p['url']] != null)
                ClipRRect(borderRadius: BorderRadius.circular(6), child: Image.memory(_bytes[p['url']]!, width: 100, height: 76, fit: BoxFit.cover)),
          ]),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            value: photoPublic,
            onChanged: (v) => setState(() => photoPublic = v),
            title: Text(tr('photo_for_citizens')),
          ),
          Row(children: [
            Expanded(child: OutlinedButton.icon(onPressed: busy ? null : () => _photo(ImageSource.camera), icon: const Icon(Icons.photo_camera), label: Text(tr('take_photo')))),
            const SizedBox(width: 8),
            Expanded(child: OutlinedButton.icon(onPressed: busy ? null : () => _photo(ImageSource.gallery), icon: const Icon(Icons.photo_library), label: Text(tr('choose_photo')))),
          ]),

          // Historique
          _title(tr('history')),
          for (final e in events.reversed)
            ListTile(
              dense: true,
              contentPadding: EdgeInsets.zero,
              leading: Icon(Icons.circle, size: 12, color: Brand.state((e['to'] ?? '') as String)),
              title: Text(e['kind'] == 'state' || e['kind'] == 'created'
                  ? tr('st_${e['to']}')
                  : e['kind'] == 'confirm'
                      ? tr('me_too')
                      : tr('change')),
              subtitle: Text([
                formatDate(e['at'] as int),
                if (e['actor'] != null) e['actor'] == 'Citoyen' ? tr('citizen') : '${e['actor']}',
                if ((e['note'] ?? '').toString().isNotEmpty) '« ${e['note']} »',
              ].join(' · ')),
            ),
          const SizedBox(height: 24),
        ]),
      ),
    );
  }
}
