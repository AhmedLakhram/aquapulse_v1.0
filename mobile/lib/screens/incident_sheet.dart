import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../api.dart';
import '../app_state.dart';
import '../i18n.dart';
import '../models.dart';
import '../theme.dart';
import 'follow_screen.dart';

String formatDate(int ms) =>
    DateFormat.yMd(currentLang == 'ar' ? 'ar' : 'fr').add_Hm().format(DateTime.fromMillisecondsSinceEpoch(ms));

/// Fiche d'un incident : détails, « Moi aussi », accès au suivi si c'est mon signalement.
Future<void> showIncidentSheet(BuildContext context, Incident i, {VoidCallback? onChanged}) =>
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: .6,
        maxChildSize: .92,
        builder: (context, scroll) => IncidentDetails(i, scroll: scroll, onChanged: onChanged),
      ),
    );

class IncidentDetails extends StatefulWidget {
  const IncidentDetails(this.i, {super.key, this.scroll, this.onChanged});
  final Incident i;
  final ScrollController? scroll;
  final VoidCallback? onChanged;

  @override
  State<IncidentDetails> createState() => _IncidentDetailsState();
}

class _IncidentDetailsState extends State<IncidentDetails> {
  bool? mine;            // vrai si j'ai signalé ou confirmé cet incident (le serveur me laisse voir le suivi)
  bool busy = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _checkMine());
  }

  Future<void> _checkMine() async {
    final api = AppScope.of(context).api;
    if (widget.i.isForecast || !(api.user?.isCitizen ?? false)) return setState(() => mine = false);
    try {
      await api.history(widget.i.id);
      if (mounted) setState(() => mine = true);
    } on ApiError {
      if (mounted) setState(() => mine = false);
    }
  }

  Future<void> _meToo() async {
    setState(() => busy = true);
    try {
      final r = await AppScope.of(context).api.confirm(widget.i.id);
      if (!mounted) return;
      showMessage(context, r['already'] == true ? tr('me_too_already') : tr('me_too_done'));
      setState(() => mine = true);
      widget.onChanged?.call();
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Widget _row(String label, String value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 5),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          SizedBox(width: 140, child: Text(label, style: const TextStyle(color: Brand.muted))),
          Expanded(child: Text(value, style: const TextStyle(fontWeight: FontWeight.w600))),
        ]),
      );

  @override
  Widget build(BuildContext context) {
    final i = widget.i;
    final api = AppScope.of(context).api;
    final canConfirm = i.isOpen && (api.user?.isCitizen ?? false) && mine == false;
    return ListView(controller: widget.scroll, padding: const EdgeInsets.fromLTRB(20, 0, 20, 28), children: [
      Row(children: [
        Icon(i.net == 'elec' ? Icons.bolt : Icons.water_drop, color: Brand.net(i.net), size: 28),
        const SizedBox(width: 8),
        Expanded(child: Text(i.kindLabel, style: Theme.of(context).textTheme.titleLarge)),
      ]),
      Text('${i.place}, ${i.gov}', style: const TextStyle(color: Brand.muted)),
      const SizedBox(height: 10),
      Wrap(spacing: 6, runSpacing: 4, children: [
        Tag(i.stateLabel, Brand.state(i.state)),
        Tag(i.srcLabel, i.isForecast ? Brand.ai : Brand.muted),
        Tag(i.levelLabel, Brand.level(i.level)),
      ]),
      const SizedBox(height: 12),
      if (i.delegation != null) _row(tr('delegation'), i.delegation!),
      _row(tr('eta'), i.eta),
      if (i.etaAt != null) _row(tr('eta_at'), formatDate(i.etaAt!)),
      if (!i.isForecast) _row(tr('people'), '${i.users}'),
      _row(tr('published'), ago(i.createdAt)),
      if (i.approx) _row(tr('position'), tr('approx_position')),
      const SizedBox(height: 10),
      Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(color: i.isForecast ? const Color(0xFFEFE9FB) : const Color(0xFFF2F6FA), borderRadius: BorderRadius.circular(8)),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(i.desc),
          if (i.isForecast) Padding(padding: const EdgeInsets.only(top: 6), child: Text(tr('ai_warning'), style: const TextStyle(fontWeight: FontWeight.w700))),
          if (i.src == 'citizen') Padding(padding: const EdgeInsets.only(top: 6), child: Text(tr('not_confirmed'), style: const TextStyle(fontStyle: FontStyle.italic))),
        ]),
      ),
      const SizedBox(height: 16),
      if (canConfirm) ...[
        FilledButton.icon(
          key: const Key('me_too'),
          onPressed: busy ? null : _meToo,
          icon: const Icon(Icons.front_hand),
          label: Text(tr('me_too')),
        ),
        Padding(padding: const EdgeInsets.only(top: 6), child: Text(tr('me_too_help'), style: const TextStyle(color: Brand.muted, fontSize: 12.5))),
      ],
      if (mine == true)
        OutlinedButton.icon(
          key: const Key('follow'),
          onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => FollowScreen(incident: i))),
          icon: const Icon(Icons.timeline),
          label: Text(tr('follow')),
        ),
    ]);
  }
}
