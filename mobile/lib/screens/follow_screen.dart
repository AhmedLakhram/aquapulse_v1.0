import 'dart:typed_data';

import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../api.dart';
import '../app_state.dart';
import '../i18n.dart';
import '../models.dart';
import '../theme.dart';
import 'incident_sheet.dart';

/// Suivi de mon signalement : étapes, messages de l'organisme, photos ; envoi d'une information
/// ou d'une photo tant que l'incident est ouvert.
class FollowScreen extends StatefulWidget {
  const FollowScreen({super.key, required this.incident});
  final Incident incident;
  @override
  State<FollowScreen> createState() => _FollowScreenState();
}

class _FollowScreenState extends State<FollowScreen> {
  Map<String, dynamic>? history;
  List<dynamic> messages = [], photos = [];
  final Map<String, Uint8List> _bytes = {};
  final text = TextEditingController();
  bool busy = false;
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

  Future<void> load() async {
    final api = AppScope.of(context).api;
    try {
      final h = await api.history(widget.incident.id);
      final m = await api.comments(widget.incident.id);
      final p = await api.attachments(widget.incident.id);
      for (final a in p) {
        final url = a['url'] as String;
        if (!_bytes.containsKey(url)) _bytes[url] = await api.photoBytes(url);   // photos protégées : chargées avec la session
      }
      if (!mounted) return;
      setState(() {
        history = h;
        messages = m;
        photos = p;
        error = null;
      });
    } on ApiError catch (e) {
      if (mounted) setState(() => error = e.message);
    }
  }

  bool get open => openStates.contains(history?['state']);

  Future<void> _send() async {
    if (text.text.trim().isEmpty) return;
    setState(() => busy = true);
    try {
      await AppScope.of(context).api.addComment(widget.incident.id, text.text.trim());
      text.clear();
      if (mounted) showMessage(context, tr('message_sent'));
      await load();
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _photo(ImageSource source) async {
    final f = await ImagePicker().pickImage(source: source, maxWidth: 2560, imageQuality: 85);
    if (f == null || !mounted) return;
    setState(() => busy = true);
    try {
      await AppScope.of(context).api.uploadPhoto(widget.incident.id, await f.readAsBytes(), f.mimeType ?? 'image/jpeg');
      if (mounted) showMessage(context, tr('photo_sent'));
      await load();
    } on ApiError catch (e) {
      if (mounted) showMessage(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final events = (history?['events'] as List?) ?? [];
    return Scaffold(
      appBar: AppBar(title: Text(tr('follow'))),
      body: RefreshIndicator(
        onRefresh: load,
        child: ListView(padding: const EdgeInsets.all(16), children: [
          Text(widget.incident.kindLabel, style: Theme.of(context).textTheme.titleLarge),
          Text('${widget.incident.delegation ?? widget.incident.place}, ${widget.incident.gov}', style: const TextStyle(color: Brand.muted)),
          if (error != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(error!, style: const TextStyle(color: Color(0xFFB3261E)))),
          if (history == null && error == null) const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator())),
          const SizedBox(height: 12),
          // Étapes
          for (final e in events)
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: Icon(Icons.circle, size: 14, color: Brand.state((e['to'] ?? '') as String)),
              title: Text(tr('st_${e['to']}')),
              subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(formatDate(e['at'] as int)),
                if ((e['note'] ?? '').toString().isNotEmpty) Text(e['note'] as String, style: const TextStyle(fontStyle: FontStyle.italic)),
              ]),
            ),
          if (messages.isNotEmpty) ...[
            const Divider(height: 24),
            Text(tr('messages'), style: Theme.of(context).textTheme.titleMedium),
            for (final m in messages)
              Container(
                margin: const EdgeInsets.only(top: 8),
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: m['author_role'] == 'citizen' ? const Color(0xFFF2F6FA) : const Color(0xFFE7F6EF),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${m['author'] == 'Citoyen' ? tr('citizen') : m['author']} · ${formatDate(m['created_at'] as int)}',
                      style: const TextStyle(color: Brand.muted, fontSize: 12)),
                  Text(m['body'] as String),
                ]),
              ),
          ],
          if (photos.isNotEmpty) ...[
            const Divider(height: 24),
            Text(tr('photos'), style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            Wrap(spacing: 8, runSpacing: 8, children: [
              for (final p in photos)
                if (_bytes[p['url']] != null)
                  ClipRRect(borderRadius: BorderRadius.circular(6),
                      child: Image.memory(_bytes[p['url']]!, width: 100, height: 76, fit: BoxFit.cover)),
            ]),
          ],
          if (open) ...[
            const Divider(height: 24),
            TextField(controller: text, maxLines: 3, maxLength: 1000, decoration: InputDecoration(labelText: tr('add_info'))),
            FilledButton(onPressed: busy ? null : _send, child: Text(tr('send'))),
            const SizedBox(height: 8),
            Row(children: [
              Expanded(child: OutlinedButton.icon(onPressed: busy ? null : () => _photo(ImageSource.camera), icon: const Icon(Icons.photo_camera), label: Text(tr('take_photo')))),
              const SizedBox(width: 8),
              Expanded(child: OutlinedButton.icon(onPressed: busy ? null : () => _photo(ImageSource.gallery), icon: const Icon(Icons.photo_library), label: Text(tr('choose_photo')))),
            ]),
            Padding(padding: const EdgeInsets.only(top: 6), child: Text(tr('photo_note'), style: const TextStyle(color: Brand.muted, fontSize: 12.5))),
          ],
        ]),
      ),
    );
  }
}
