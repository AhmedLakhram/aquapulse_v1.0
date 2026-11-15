import 'dart:typed_data';

import 'package:flutter_map/flutter_map.dart';
import 'package:geolocator/geolocator.dart';
import 'package:image_picker/image_picker.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../api.dart';
import '../app_state.dart';
import '../config.dart';
import '../i18n.dart';
import '../theme.dart';

/// Limites grossières de la Tunisie (mêmes valeurs que backend/app/geo.py).
bool insideTunisia(double lat, double lng) => lat >= 30.0 && lat <= 37.6 && lng >= 7.5 && lng <= 11.7;

/// Signalement : type, description, position (GPS du téléphone ou point sur la carte), photo facultative.
class ReportScreen extends StatefulWidget {
  const ReportScreen({super.key});
  @override
  State<ReportScreen> createState() => _ReportScreenState();
}

class _ReportScreenState extends State<ReportScreen> {
  String type = 'elec';
  final desc = TextEditingController();
  final map = MapController();
  LatLng? point;
  double? accuracy;
  bool locating = false, sending = false;
  Uint8List? photo;
  String photoMime = 'image/jpeg';

  @override
  void dispose() {
    desc.dispose();
    super.dispose();
  }

  Future<void> _locate() async {
    setState(() => locating = true);
    try {
      if (!await Geolocator.isLocationServiceEnabled()) throw ApiError(0, tr('gps_off'));
      var perm = await Geolocator.checkPermission();
      if (perm == LocationPermission.denied) perm = await Geolocator.requestPermission();
      if (perm == LocationPermission.denied || perm == LocationPermission.deniedForever) throw ApiError(0, tr('gps_denied'));
      final p = await Geolocator.getCurrentPosition(
          locationSettings: const LocationSettings(accuracy: LocationAccuracy.high, timeLimit: Duration(seconds: 20)));
      if (!insideTunisia(p.latitude, p.longitude)) throw ApiError(0, tr('gps_outside'));
      setState(() {
        point = LatLng(p.latitude, p.longitude);
        accuracy = p.accuracy;
      });
      map.move(point!, 15);
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } catch (e) {
      if (mounted) showMessage(context, tr('gps_off'), error: true);
    } finally {
      if (mounted) setState(() => locating = false);
    }
  }

  Future<void> _pick(ImageSource source) async {
    // L'application réduit déjà l'image ; le serveur la réencode et supprime toutes les métadonnées (GPS compris).
    final f = await ImagePicker().pickImage(source: source, maxWidth: 2560, imageQuality: 85);
    if (f == null) return;
    final bytes = await f.readAsBytes();
    setState(() {
      photo = bytes;
      photoMime = f.mimeType ?? (f.name.toLowerCase().endsWith('.png') ? 'image/png' : 'image/jpeg');
    });
  }

  Future<void> _send() async {
    if (point == null) return showMessage(context, tr('no_position'), error: true);
    final api = AppScope.of(context).api;
    setState(() => sending = true);
    try {
      final r = await api.report(type, desc.text.trim(), point!.latitude, point!.longitude);
      final inc = r['incident'] as Map<String, dynamic>;
      String msg = r['merged'] == true ? tr('report_merged') : tr('report_sent');
      if (photo != null) {
        try {
          await api.uploadPhoto(inc['id'] as int, photo!, photoMime);
        } on ApiError catch (e) {
          msg = tr('photo_failed', {'n': e.message});
        }
      }
      if (!mounted) return;
      showMessage(context, msg);
      Navigator.of(context).pop(true);
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(tr('report_title'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Text(tr('type'), style: Theme.of(context).textTheme.titleSmall),
        const SizedBox(height: 6),
        SegmentedButton<String>(
          showSelectedIcon: false,
          segments: [
            ButtonSegment(value: 'elec', icon: const Icon(Icons.bolt), label: Text(tr('type_elec'))),
            ButtonSegment(value: 'water', icon: const Icon(Icons.water_drop), label: Text(tr('type_water'))),
            ButtonSegment(value: 'leak', icon: const Icon(Icons.water_damage), label: Text(tr('type_leak'))),
          ],
          selected: {type},
          onSelectionChanged: (s) => setState(() => type = s.first),
        ),
        const SizedBox(height: 16),
        TextField(
          key: const Key('desc'),
          controller: desc,
          maxLines: 3,
          maxLength: 500,
          decoration: InputDecoration(labelText: tr('description'), hintText: tr('description_hint')),
        ),
        Text(tr('position'), style: Theme.of(context).textTheme.titleSmall),
        const SizedBox(height: 6),
        OutlinedButton.icon(
          key: const Key('gps'),
          onPressed: locating ? null : _locate,
          icon: locating ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.my_location),
          label: Text(locating ? tr('gps_locating') : tr('use_gps')),
        ),
        if (accuracy != null) Text(tr('gps_accuracy', {'n': accuracy!.round().toString()}), style: const TextStyle(color: Brand.muted)),
        Padding(padding: const EdgeInsets.symmetric(vertical: 6), child: Text(tr('pick_on_map'), style: const TextStyle(color: Brand.muted))),
        SizedBox(
          height: 240,
          child: ClipRRect(
            borderRadius: BorderRadius.circular(10),
            child: FlutterMap(
              mapController: map,
              options: MapOptions(
                initialCenter: const LatLng(34.2, 9.6),
                initialZoom: 5.6,
                onTap: (_, p) {
                  if (!insideTunisia(p.latitude, p.longitude)) return showMessage(context, tr('gps_outside'), error: true);
                  setState(() {
                    point = p;
                    accuracy = null;
                  });
                },
              ),
              children: [
                TileLayer(urlTemplate: Config.tileUrl, userAgentPackageName: Config.userAgent),
                if (point != null)
                  MarkerLayer(markers: [Marker(point: point!, width: 40, height: 40, child: const Icon(Icons.location_pin, color: Brand.red, size: 40))]),
                RichAttributionWidget(attributions: [TextSourceAttribution(tr('osm_credit'))]),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        Text(tr('photo_optional'), style: Theme.of(context).textTheme.titleSmall),
        const SizedBox(height: 6),
        if (photo != null) ...[
          ClipRRect(borderRadius: BorderRadius.circular(8), child: Image.memory(photo!, height: 160, fit: BoxFit.cover)),
          TextButton.icon(onPressed: () => setState(() => photo = null), icon: const Icon(Icons.delete_outline), label: Text(tr('remove_photo'))),
        ] else
          Row(children: [
            Expanded(child: OutlinedButton.icon(onPressed: () => _pick(ImageSource.camera), icon: const Icon(Icons.photo_camera), label: Text(tr('take_photo')))),
            const SizedBox(width: 8),
            Expanded(child: OutlinedButton.icon(onPressed: () => _pick(ImageSource.gallery), icon: const Icon(Icons.photo_library), label: Text(tr('choose_photo')))),
          ]),
        Padding(padding: const EdgeInsets.only(top: 6), child: Text(tr('photo_note'), style: const TextStyle(color: Brand.muted, fontSize: 12.5))),
        const SizedBox(height: 8),
        Text(tr('privacy_note'), style: const TextStyle(color: Brand.muted, fontSize: 12.5)),
        const SizedBox(height: 16),
        FilledButton(
          key: const Key('send_report'),
          onPressed: sending ? null : _send,
          child: sending ? const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white)) : Text(tr('send')),
        ),
      ]),
    );
  }
}
