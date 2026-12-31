import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'nexora_api.dart';

const _bg = Color(0xFF080B12);
const _panel = Color(0xFF111827);
const _accent = Color(0xFF48D9D0);

/// Owner-only panel inside the app: overview, pending approvals, errors.
class AdminPage extends StatefulWidget {
  const AdminPage({super.key, required this.server});

  final String server;

  @override
  State<AdminPage> createState() => _AdminPageState();
}

class _AdminPageState extends State<AdminPage> {
  static const _keyPref = 'nexora_admin_key';

  final keyField = TextEditingController();
  String adminKey = '';
  bool loading = false;
  String? error;
  Map<String, dynamic> overview = const {};
  List<Map<String, dynamic>> pending = const [];
  List<Map<String, dynamic>> errors = const [];

  @override
  void initState() {
    super.initState();
    _loadKey();
  }

  Future<void> _loadKey() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final saved = prefs.getString(_keyPref)?.trim() ?? '';
      if (!mounted || saved.isEmpty) return;
      setState(() {
        adminKey = saved;
        keyField.text = saved;
      });
      await refresh();
    } catch (_) {
      // ignore: the user can type the key again
    }
  }

  Future<void> _saveKey(String value) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_keyPref, value);
    } catch (_) {
      // ignore
    }
  }

  Future<void> refresh() async {
    final key = keyField.text.trim();
    if (key.isEmpty) {
      setState(() => error = 'اكتب مفتاح الإدارة الأول.');
      return;
    }
    setState(() {
      loading = true;
      error = null;
      adminKey = key;
    });
    final api = NexoraApi(baseUrl: widget.server);
    try {
      final results = await Future.wait([
        api.adminOverview(key),
        api.pendingApprovals(key),
        api.adminErrors(key),
      ]);
      final overviewData = results[0] as Map<String, dynamic>;
      final pendingData = results[1] as List<Map<String, dynamic>>;
      final errorList = results[2] as List<Map<String, dynamic>>;
      if (!mounted) return;
      setState(() {
        overview = overviewData;
        pending = pendingData;
        errors = errorList;
      });
      await _saveKey(key);
    } on NexoraHttpException catch (e) {
      if (!mounted) return;
      setState(() => error = e.statusCode == 401
          ? 'المفتاح غلط أو الخادم مش متظبط عليه مفتاح إدارة.'
          : 'الخادم رد بخطأ ${e.statusCode}.');
    } catch (e) {
      if (!mounted) return;
      setState(() => error = 'مش قادر أوصل للخادم على ${widget.server}.');
    } finally {
      api.close();
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> decide(String actionId, bool approve) async {
    final api = NexoraApi(baseUrl: widget.server);
    try {
      await api.decideApproval(
        adminKey: adminKey,
        actionId: actionId,
        approve: approve,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(approve ? 'تمت الموافقة والتنفيذ.' : 'تم الرفض.')),
      );
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('الإجراء ما اتنفذش. جرّب تحديث الصفحة.')),
      );
    } finally {
      api.close();
      await refresh();
    }
  }

  @override
  void dispose() {
    keyField.dispose();
    super.dispose();
  }

  String _statValue(String key) {
    final stats = overview['stats'];
    if (stats is Map && stats[key] != null) return '${stats[key]}';
    return '0';
  }

  Widget _stat(String label, String value) => Expanded(
        child: Container(
          margin: const EdgeInsets.all(4),
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            color: _panel,
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: const Color(0x1AFFFFFF)),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(label,
                  style: const TextStyle(fontSize: 11, color: Colors.white54)),
              const SizedBox(height: 4),
              Text(
                value,
                textDirection: TextDirection.ltr,
                style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
              ),
            ],
          ),
        ),
      );

  @override
  Widget build(BuildContext context) => Directionality(
        textDirection: TextDirection.rtl,
        child: Scaffold(
          backgroundColor: _bg,
          appBar: AppBar(
            backgroundColor: _bg,
            title: const Text('لوحة الإدارة'),
            actions: [
              IconButton(
                onPressed: loading ? null : refresh,
                icon: const Icon(Icons.refresh_rounded),
              ),
            ],
          ),
          body: ListView(
            padding: const EdgeInsets.all(12),
            children: [
              Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: keyField,
                      obscureText: true,
                      decoration: const InputDecoration(
                        labelText: 'مفتاح الإدارة',
                        border: OutlineInputBorder(),
                        isDense: true,
                      ),
                      onSubmitted: (_) => refresh(),
                    ),
                  ),
                  const SizedBox(width: 8),
                  FilledButton(
                    onPressed: loading ? null : refresh,
                    child: const Text('دخول'),
                  ),
                ],
              ),
              if (error != null)
                Padding(
                  padding: const EdgeInsets.only(top: 10),
                  child: Text(error!,
                      style: const TextStyle(color: Color(0xFFFF8A80))),
                ),
              if (loading)
                const Padding(
                  padding: EdgeInsets.all(16),
                  child: Center(child: CircularProgressIndicator(color: _accent)),
                ),
              if (!loading && overview.isNotEmpty) ...[
                Row(
                  children: [
                    _stat('المهام', _statValue("tasks")),
                    _stat('الموافقات', pending.length.toString()),
                    _stat('الأخطاء', errors.length.toString()),
                  ],
                ),
                const SizedBox(height: 10),
                const Text('موافقات معلّقة',
                    style: TextStyle(fontWeight: FontWeight.bold)),
                const SizedBox(height: 6),
                if (pending.isEmpty)
                  const Text('مفيش إجراءات مستنية موافقة.',
                      style: TextStyle(color: Colors.white54, fontSize: 12)),
                ...pending.map(
                  (item) => Container(
                    margin: const EdgeInsets.symmetric(vertical: 5),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: _panel,
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: const Color(0x1AFFFFFF)),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${item['tool'] ?? item['action'] ?? 'إجراء'}',
                          style: const TextStyle(
                              fontWeight: FontWeight.bold, color: _accent),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          jsonEncode(item['args'] ?? item['arguments'] ?? {}),
                          textDirection: TextDirection.ltr,
                          style: const TextStyle(
                              fontSize: 11, color: Colors.white70),
                        ),
                        const SizedBox(height: 8),
                        Row(
                          children: [
                            FilledButton(
                              onPressed: () =>
                                  decide('${item['id']}', true),
                              child: const Text('موافقة'),
                            ),
                            const SizedBox(width: 8),
                            OutlinedButton(
                              onPressed: () =>
                                  decide('${item['id']}', false),
                              child: const Text('رفض'),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 12),
                const Text('آخر الأخطاء',
                    style: TextStyle(fontWeight: FontWeight.bold)),
                const SizedBox(height: 6),
                if (errors.isEmpty)
                  const Text('مفيش أخطاء مسجلة.',
                      style: TextStyle(color: Colors.white54, fontSize: 12)),
                ...errors.take(10).map(
                      (e) => Padding(
                        padding: const EdgeInsets.symmetric(vertical: 3),
                        child: Text(
                          '${e['where'] ?? ''}: ${e['detail'] ?? ''}',
                          style: const TextStyle(
                              fontSize: 11, color: Colors.white60),
                        ),
                      ),
                    ),
              ],
            ],
          ),
        ),
      );
}
