import 'package:material_ui/material_ui.dart';

import '../i18n.dart';
import '../models.dart';
import '../theme.dart';

/// Liste des incidents en cours (les plus graves d'abord), filtrable par réseau.
class ListScreen extends StatefulWidget {
  const ListScreen({super.key, required this.incidents, required this.loading, this.error, required this.onRefresh, required this.onOpen});
  final List<Incident> incidents;
  final bool loading;
  final String? error;
  final Future<void> Function() onRefresh;
  final void Function(Incident) onOpen;

  @override
  State<ListScreen> createState() => _ListScreenState();
}

class _ListScreenState extends State<ListScreen> {
  String net = 'all';
  static const _rank = {'high': 0, 'mid': 1, 'low': 2};

  @override
  Widget build(BuildContext context) {
    final list = widget.incidents.where((i) => net == 'all' || i.net == net).toList()
      ..sort((a, b) => a.isForecast != b.isForecast
          ? (a.isForecast ? 1 : -1)
          : (_rank[a.level]! - _rank[b.level]!) != 0
              ? _rank[a.level]! - _rank[b.level]!
              : b.createdAt - a.createdAt);
    return RefreshIndicator(
      onRefresh: widget.onRefresh,
      child: ListView(
        padding: const EdgeInsets.only(bottom: 90),
        children: [
          Padding(
            padding: const EdgeInsets.all(12),
            child: Wrap(spacing: 8, children: [
              for (final n in ['all', 'elec', 'water'])
                ChoiceChip(label: Text(tr(n)), selected: net == n, onSelected: (_) => setState(() => net = n)),
            ]),
          ),
          if (widget.error != null)
            ListTile(
              leading: const Icon(Icons.cloud_off),
              title: Text(widget.error!),
              trailing: TextButton(onPressed: widget.onRefresh, child: Text(tr('retry'))),
            ),
          if (!widget.loading && widget.error == null && list.isEmpty)
            Padding(padding: const EdgeInsets.all(32), child: Center(child: Text(tr('no_incident')))),
          for (final i in list) IncidentTile(i, onTap: () => widget.onOpen(i)),
        ],
      ),
    );
  }
}

class IncidentTile extends StatelessWidget {
  const IncidentTile(this.i, {super.key, required this.onTap});
  final Incident i;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Card(
        margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 5),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(10),
          side: BorderSide(color: i.isForecast ? Brand.ai : Brand.net(i.net), width: 1.2),
        ),
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(10),
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Icon(i.net == 'elec' ? Icons.bolt : Icons.water_drop, color: Brand.net(i.net)),
                const SizedBox(width: 6),
                Expanded(child: Text(i.kindLabel, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15))),
              ]),
              const SizedBox(height: 4),
              Text('${i.delegation ?? i.place}, ${i.gov} · ${ago(i.createdAt)}', style: const TextStyle(color: Brand.muted)),
              const SizedBox(height: 8),
              Wrap(spacing: 6, runSpacing: 4, children: [
                Tag(i.stateLabel, Brand.state(i.state)),
                Tag(i.srcLabel, i.isForecast ? Brand.ai : Brand.muted),
                Tag(i.levelLabel, Brand.level(i.level)),
              ]),
            ]),
          ),
        ),
      );
}
