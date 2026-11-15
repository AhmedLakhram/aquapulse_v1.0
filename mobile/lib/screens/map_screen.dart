import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../config.dart';
import '../i18n.dart';
import '../models.dart';
import '../theme.dart';

/// Carte nationale (OpenStreetMap, comme le site). Les signalements citoyens arrivent déjà floutés
/// par le serveur (≈ 500 m) : l'application ne reçoit jamais la position exacte d'un autre citoyen.
class MapScreen extends StatefulWidget {
  const MapScreen({super.key, required this.incidents, required this.onOpen});
  final List<Incident> incidents;
  final void Function(Incident) onOpen;

  @override
  State<MapScreen> createState() => _MapScreenState();
}

class _MapScreenState extends State<MapScreen> {
  String net = 'all';

  @override
  Widget build(BuildContext context) {
    final shown = widget.incidents.where((i) => net == 'all' || i.net == net).toList();
    return Stack(children: [
      FlutterMap(
        options: const MapOptions(
          initialCenter: LatLng(34.2, 9.6),
          initialZoom: 6,
          minZoom: 5,
          maxZoom: 17,
          interactionOptions: InteractionOptions(flags: InteractiveFlag.all & ~InteractiveFlag.rotate),
        ),
        children: [
          TileLayer(urlTemplate: Config.tileUrl, userAgentPackageName: Config.userAgent),
          MarkerLayer(markers: [
            for (final i in shown)
              Marker(
                point: LatLng(i.lat, i.lng),
                width: 34,
                height: 34,
                child: GestureDetector(
                  onTap: () => widget.onOpen(i),
                  child: Semantics(
                    button: true,
                    label: '${i.kindLabel}, ${i.gov}',
                    child: Container(
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: Brand.net(i.net).withValues(alpha: i.isForecast ? .25 : .9),
                        border: Border.all(color: i.isForecast ? Brand.ai : Brand.level(i.level), width: 3),
                      ),
                      child: Icon(i.net == 'elec' ? Icons.bolt : Icons.water_drop, size: 16, color: Colors.white),
                    ),
                  ),
                ),
              ),
          ]),
          RichAttributionWidget(attributions: [TextSourceAttribution(tr('osm_credit'))]),
        ],
      ),
      PositionedDirectional(
        top: 10,
        start: 10,
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(4),
            child: SegmentedButton<String>(
              showSelectedIcon: false,
              segments: [
                ButtonSegment(value: 'all', label: Text(tr('all'))),
                ButtonSegment(value: 'elec', icon: const Icon(Icons.bolt, size: 18), label: Text(tr('elec'))),
                ButtonSegment(value: 'water', icon: const Icon(Icons.water_drop, size: 18), label: Text(tr('water'))),
              ],
              selected: {net},
              onSelectionChanged: (s) => setState(() => net = s.first),
            ),
          ),
        ),
      ),
    ]);
  }
}
