import 'package:flutter_map/flutter_map.dart';
import 'package:geolocator/geolocator.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../api.dart';
import '../app_state.dart';
import '../config.dart';
import '../i18n.dart';
import '../models.dart';
import '../risk.dart' show Gov;
import '../theme.dart';
import 'incident_sheet.dart' show formatDate;
import 'info_screens.dart' show loadGovs;
import 'report_screen.dart' show insideTunisia;

/// Choix d'une position : GPS du téléphone ou point touché sur la carte.
class PositionPicker extends StatefulWidget {
  const PositionPicker({super.key, required this.onChanged, this.center});
  final void Function(LatLng) onChanged;
  final LatLng? center;
  @override
  State<PositionPicker> createState() => _PositionPickerState();
}

class _PositionPickerState extends State<PositionPicker> {
  final map = MapController();
  LatLng? point;
  bool locating = false;

  void _set(LatLng p) {
    setState(() => point = p);
    widget.onChanged(p);
  }

  @override
  void didUpdateWidget(PositionPicker old) {
    super.didUpdateWidget(old);
    if (widget.center != null && widget.center != old.center && point == null) map.move(widget.center!, 10);
  }

  Future<void> _locate() async {
    setState(() => locating = true);
    try {
      if (!await Geolocator.isLocationServiceEnabled()) throw ApiError(0, tr('gps_off'));
      var perm = await Geolocator.checkPermission();
      if (perm == LocationPermission.denied) perm = await Geolocator.requestPermission();
      if (perm == LocationPermission.denied || perm == LocationPermission.deniedForever) throw ApiError(0, tr('gps_denied'));
      final p = await Geolocator.getCurrentPosition(locationSettings: const LocationSettings(accuracy: LocationAccuracy.high, timeLimit: Duration(seconds: 20)));
      if (!insideTunisia(p.latitude, p.longitude)) throw ApiError(0, tr('gps_outside'));
      _set(LatLng(p.latitude, p.longitude));
      map.move(point!, 15);
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } catch (_) {
      if (mounted) showMessage(context, tr('gps_off'), error: true);
    } finally {
      if (mounted) setState(() => locating = false);
    }
  }

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        OutlinedButton.icon(
          onPressed: locating ? null : _locate,
          icon: const Icon(Icons.my_location),
          label: Text(locating ? tr('gps_locating') : tr('use_gps')),
        ),
        Padding(padding: const EdgeInsets.symmetric(vertical: 6), child: Text(tr('pick_on_map'), style: const TextStyle(color: Brand.muted))),
        SizedBox(
          height: 220,
          child: ClipRRect(
            borderRadius: BorderRadius.circular(10),
            child: FlutterMap(
              mapController: map,
              options: MapOptions(
                initialCenter: widget.center ?? const LatLng(34.2, 9.6),
                initialZoom: widget.center == null ? 6 : 10,
                onTap: (_, p) {
                  if (insideTunisia(p.latitude, p.longitude)) _set(p);
                },
              ),
              children: [
                TileLayer(urlTemplate: Config.tileUrl, userAgentPackageName: Config.userAgent),
                if (point != null) MarkerLayer(markers: [Marker(point: point!, child: const Icon(Icons.location_on, color: Brand.red, size: 36))]),
                RichAttributionWidget(attributions: [TextSourceAttribution(tr('osm_credit'))]),
              ],
            ),
          ),
        ),
        if (point != null)
          Text('${point!.latitude.toStringAsFixed(5)}, ${point!.longitude.toStringAsFixed(5)}',
              textDirection: TextDirection.ltr, style: const TextStyle(color: Brand.muted, fontSize: 12)),
      ]);
}

/// Réseau d'un agent (l'administrateur choisit).
String? netOf(AppUser u) => u.role == 'steg' ? 'elec' : u.role == 'sonede' ? 'water' : null;

Future<DateTime?> pickDateTime(BuildContext context, {DateTime? initial}) async {
  final now = DateTime.now();
  final d = await showDatePicker(context: context, firstDate: now.subtract(const Duration(days: 1)), lastDate: now.add(const Duration(days: 365)), initialDate: initial ?? now);
  if (d == null || !context.mounted) return null;
  final t = await showTimePicker(context: context, initialTime: TimeOfDay.fromDateTime(initial ?? now.add(const Duration(hours: 1))));
  return DateTime(d.year, d.month, d.day, t?.hour ?? 8, t?.minute ?? 0);
}

const kindsByNet = {
  'elec': ["Coupure d'électricité", 'Défaut de ligne', 'Surcharge de poste'],
  'water': ["Coupure d'eau", 'Fuite sur conduite', 'Baisse de pression'],
};

/// Publication d'un incident officiel (agent ou administrateur), comme l'onglet « Publier un incident » du site.
class PublishIncidentScreen extends StatefulWidget {
  const PublishIncidentScreen({super.key});
  @override
  State<PublishIncidentScreen> createState() => _PublishIncidentScreenState();
}

class _PublishIncidentScreenState extends State<PublishIncidentScreen> {
  String net = 'elec', level = 'mid', state = 'in_progress';
  String? gov;
  List<Gov> govs = [];
  final kind = TextEditingController(), place = TextEditingController(), eta = TextEditingController(), desc = TextEditingController();
  LatLng? point;
  bool busy = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final api = AppScope.of(context).api;
      final u = api.user!;
      net = netOf(u) ?? 'elec';
      kind.text = kindsByNet[net]!.first;
      final all = await loadGovs(api);
      if (!mounted) return;
      setState(() {
        govs = all.where((g) => u.govs.isEmpty || u.govs.contains(g.name)).toList();
        gov = govs.isEmpty ? null : govs.first.name;
      });
    });
  }

  @override
  void dispose() {
    for (final c in [kind, place, eta, desc]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _send() async {
    if (point == null) return showMessage(context, tr('no_position'), error: true);
    if (kind.text.trim().length < 3 || place.text.trim().length < 2 || gov == null) return showMessage(context, tr('fill_fields'), error: true);
    setState(() => busy = true);
    try {
      await AppScope.of(context).api.publishIncident({
        'net': net, 'kind': kind.text.trim(), 'gov': gov, 'place': place.text.trim(), 'lat': point!.latitude, 'lng': point!.longitude,
        'level': level, 'state': state, 'eta': eta.text.trim().isEmpty ? 'Non estimé' : eta.text.trim(), 'description': desc.text.trim(),
      });
      if (!mounted) return;
      showMessage(context, tr('published_ok'));
      Navigator.of(context).pop(true);
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final u = AppScope.of(context).api.user!;
    final center = govs.where((g) => g.name == gov).map((g) => LatLng(g.lat, g.lng)).firstOrNull;
    return Scaffold(
      appBar: AppBar(title: Text(tr('publish_incident'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Text(tr('publish_hint'), style: const TextStyle(color: Brand.muted)),
        const SizedBox(height: 12),
        if (u.role == 'admin')
          SegmentedButton<String>(
            segments: [ButtonSegment(value: 'elec', label: Text(tr('elec'))), ButtonSegment(value: 'water', label: Text(tr('water')))],
            selected: {net},
            onSelectionChanged: (s) => setState(() {
              net = s.first;
              kind.text = kindsByNet[net]!.first;
            }),
          ),
        const SizedBox(height: 12),
        TextField(key: const Key('pub_kind'), controller: kind, maxLength: 80, decoration: InputDecoration(labelText: tr('type'))),
        Wrap(spacing: 6, children: [
          for (final k in kindsByNet[net]!) ActionChip(label: Text(k), onPressed: () => setState(() => kind.text = k)),
        ]),
        const SizedBox(height: 8),
        DropdownButtonFormField<String>(
          key: ValueKey(govs.length),
          initialValue: gov,
          decoration: InputDecoration(labelText: tr('governorate')),
          items: [for (final g in govs) DropdownMenuItem(value: g.name, child: Text(g.name))],
          onChanged: (v) => setState(() => gov = v),
        ),
        const SizedBox(height: 12),
        TextField(key: const Key('pub_place'), controller: place, maxLength: 80, decoration: InputDecoration(labelText: tr('place'), hintText: tr('place_hint'))),
        Row(children: [
          Expanded(
            child: DropdownButtonFormField<String>(
              initialValue: level,
              decoration: InputDecoration(labelText: tr('level')),
              items: [for (final l in ['low', 'mid', 'high']) DropdownMenuItem(value: l, child: Text(tr('level_$l')))],
              onChanged: (v) => setState(() => level = v ?? level),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: DropdownButtonFormField<String>(
              initialValue: state,
              decoration: InputDecoration(labelText: tr('status')),
              items: [for (final s in ['in_progress', 'accepted']) DropdownMenuItem(value: s, child: Text(tr('st_$s')))],
              onChanged: (v) => setState(() => state = v ?? state),
            ),
          ),
        ]),
        const SizedBox(height: 12),
        TextField(controller: eta, maxLength: 120, decoration: InputDecoration(labelText: tr('eta'), hintText: tr('eta_hint'))),
        TextField(controller: desc, maxLines: 3, maxLength: 500, decoration: InputDecoration(labelText: tr('description'))),
        Text(tr('position'), style: Theme.of(context).textTheme.titleSmall),
        const SizedBox(height: 6),
        PositionPicker(center: center, onChanged: (p) => point = p),
        const SizedBox(height: 16),
        FilledButton(key: const Key('pub_send'), onPressed: busy ? null : _send, child: Text(tr('publish_incident'))),
      ]),
    );
  }
}

/// Annonce d'une interruption programmée (agent ou administrateur).
class ScheduleScreen extends StatefulWidget {
  const ScheduleScreen({super.key});
  @override
  State<ScheduleScreen> createState() => _ScheduleScreenState();
}

class _ScheduleScreenState extends State<ScheduleScreen> {
  String net = 'elec';
  String? gov;
  List<Gov> govs = [];
  final place = TextEditingController(), why = TextEditingController();
  DateTime? start, end;
  LatLng? point;
  bool busy = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final api = AppScope.of(context).api;
      final u = api.user!;
      net = netOf(u) ?? 'elec';
      final all = await loadGovs(api);
      if (!mounted) return;
      setState(() {
        govs = all.where((g) => u.govs.isEmpty || u.govs.contains(g.name)).toList();
        gov = govs.isEmpty ? null : govs.first.name;
      });
    });
  }

  @override
  void dispose() {
    place.dispose();
    why.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    if (point == null) return showMessage(context, tr('no_position'), error: true);
    if (start == null || end == null || place.text.trim().length < 2 || why.text.trim().length < 3 || gov == null) {
      return showMessage(context, tr('fill_fields'), error: true);
    }
    if (!end!.isAfter(start!)) return showMessage(context, tr('end_after_start'), error: true);
    setState(() => busy = true);
    try {
      await AppScope.of(context).api.publishScheduled({
        'net': net, 'gov': gov, 'place': place.text.trim(), 'why': why.text.trim(),
        'starts_at': start!.millisecondsSinceEpoch, 'ends_at': end!.millisecondsSinceEpoch, 'lat': point!.latitude, 'lng': point!.longitude,
      });
      if (!mounted) return;
      showMessage(context, tr('published_ok'));
      Navigator.of(context).pop(true);
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final u = AppScope.of(context).api.user!;
    final center = govs.where((g) => g.name == gov).map((g) => LatLng(g.lat, g.lng)).firstOrNull;
    return Scaffold(
      appBar: AppBar(title: Text(tr('schedule_title'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        if (u.role == 'admin')
          SegmentedButton<String>(
            segments: [ButtonSegment(value: 'elec', label: Text(tr('elec'))), ButtonSegment(value: 'water', label: Text(tr('water')))],
            selected: {net},
            onSelectionChanged: (s) => setState(() => net = s.first),
          ),
        const SizedBox(height: 12),
        DropdownButtonFormField<String>(
          key: ValueKey(govs.length),
          initialValue: gov,
          decoration: InputDecoration(labelText: tr('governorate')),
          items: [for (final g in govs) DropdownMenuItem(value: g.name, child: Text(g.name))],
          onChanged: (v) => setState(() => gov = v),
        ),
        const SizedBox(height: 12),
        TextField(controller: place, maxLength: 80, decoration: InputDecoration(labelText: tr('zone'))),
        TextField(controller: why, maxLength: 200, decoration: InputDecoration(labelText: tr('reason'), hintText: tr('reason_hint'))),
        OutlinedButton.icon(
          icon: const Icon(Icons.event),
          label: Text(start == null ? tr('start') : '${tr('start')} : ${formatDate(start!.millisecondsSinceEpoch)}'),
          onPressed: () async {
            final d = await pickDateTime(context, initial: start);
            if (d != null) setState(() => start = d);
          },
        ),
        OutlinedButton.icon(
          icon: const Icon(Icons.event_available),
          label: Text(end == null ? tr('end') : '${tr('end')} : ${formatDate(end!.millisecondsSinceEpoch)}'),
          onPressed: () async {
            final d = await pickDateTime(context, initial: end ?? start);
            if (d != null) setState(() => end = d);
          },
        ),
        const SizedBox(height: 12),
        PositionPicker(center: center, onChanged: (p) => point = p),
        const SizedBox(height: 16),
        FilledButton(onPressed: busy ? null : _send, child: Text(tr('schedule_send'))),
      ]),
    );
  }
}
