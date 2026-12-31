import 'package:flutter/material.dart';

import 'chat_store.dart';
import 'nexora_api.dart';
import 'theme.dart';

/// Account, server address, password and data deletion.
class SettingsPage extends StatefulWidget {
  const SettingsPage({super.key, required this.server, required this.session});

  final String server;
  final Session session;

  @override
  State<SettingsPage> createState() => _SettingsPageState();
}

class _SettingsPageState extends State<SettingsPage> {
  late final TextEditingController serverField = TextEditingController(text: widget.server);
  final passwordField = TextEditingController();
  bool busy = false;
  int? memoryCount;
  String? note;
  bool noteIsError = false;

  Future<void> _loadMemory() async {
    if (widget.session.deviceId.isEmpty) {
      setState(() => memoryCount = 0);
      return;
    }
    final api = NexoraApi(baseUrl: widget.server);
    try {
      final data = await api.memory(widget.session.deviceId);
      final items = data['items'];
      if (!mounted) return;
      setState(() => memoryCount = items is List ? items.length : 0);
    } catch (_) {
      if (mounted) setState(() => memoryCount = 0);
    } finally {
      api.close();
    }
  }

  Future<void> _clearMemory() async {
    setState(() => busy = true);
    final api = NexoraApi(baseUrl: widget.server);
    try {
      await api.clearMemory(userId: widget.session.deviceId, token: widget.session.token);
      _say('اتمسحت الذاكرة.');
      await _loadMemory();
    } catch (_) {
      _say('مش قادر أمسح الذاكرة دلوقتي.', isError: true);
    } finally {
      api.close();
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  void initState() {
    super.initState();
    _loadMemory();
  }

  @override
  void dispose() {
    serverField.dispose();
    passwordField.dispose();
    super.dispose();
  }

  void _say(String message, {bool isError = false}) {
    setState(() {
      note = message;
      noteIsError = isError;
    });
  }

  Future<void> _saveServer() async {
    final value = NexoraApi.normalizeBaseUrl(serverField.text);
    if (value.isEmpty) return;
    setState(() => busy = true);
    final api = NexoraApi(baseUrl: value);
    try {
      await api.health();
      await widget.session.ensure(api);
      _say('تم الاتصال بالخادم.');
      if (mounted) Navigator.of(context).pop(value);
    } catch (_) {
      _say('مش قادر أوصل للخادم على $value', isError: true);
    } finally {
      api.close();
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _savePassword() async {
    final password = passwordField.text.trim();
    if (password.length < 8) {
      _say('كلمة السر لازم 8 حروف على الأقل.', isError: true);
      return;
    }
    setState(() => busy = true);
    final api = NexoraApi(baseUrl: widget.server);
    try {
      if (widget.session.deviceId.isEmpty) {
        await widget.session.ensure(api);
      }
      await widget.session.setPassword(api, password);
      passwordField.clear();
      _say('تم حفظ كلمة السر — تقدر تسجّل الدخول بيها على أي جهاز.');
    } catch (_) {
      _say('مش قادر أحفظ كلمة السر دلوقتي.', isError: true);
    } finally {
      api.close();
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _login() async {
    final password = passwordField.text.trim();
    if (password.isEmpty) {
      _say('اكتب كلمة السر الأول.', isError: true);
      return;
    }
    setState(() => busy = true);
    final api = NexoraApi(baseUrl: widget.server);
    try {
      await widget.session.login(api, password);
      passwordField.clear();
      _say('تم تسجيل الدخول.');
    } on NexoraHttpException catch (e) {
      _say(e.statusCode == 423
          ? 'الحساب مقفول مؤقتًا بعد محاولات كتير. استنى 10 دقايق.'
          : 'كلمة السر غلط.', isError: true);
    } catch (_) {
      _say('مش قادر أسجّل الدخول دلوقتي.', isError: true);
    } finally {
      api.close();
      if (mounted) setState(() => busy = false);
    }
  }

  Future<void> _deleteAccount() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: kNxPanel,
        title: const Text('حذف الحساب؟'),
        content: const Text('هيتحذف حسابك ومحادثاتك وطلبات الاشتراك نهائيًا. الخطوة دي مش بترجع.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('إلغاء')),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: const Color(0xFF8E2A2A)),
            onPressed: () => Navigator.pop(context, true),
            child: const Text('احذف'),
          ),
        ],
      ),
    );
    if (confirmed != true) return;
    setState(() => busy = true);
    final api = NexoraApi(baseUrl: widget.server);
    try {
      await api.deleteAccount(userId: widget.session.deviceId, token: widget.session.token);
      await widget.session.clear();
      _say('تم حذف الحساب.');
    } catch (_) {
      _say('مش قادر أحذف الحساب دلوقتي. جرّب تاني أو ابعت إيميل للدعم.', isError: true);
    } finally {
      api.close();
      if (mounted) setState(() => busy = false);
    }
  }

  Widget _row(String label, String value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(
          children: [
            Text(label, style: const TextStyle(fontSize: 13, color: kNxMuted)),
            const Spacer(),
            Flexible(
              child: Text(value,
                  textDirection: TextDirection.ltr,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontSize: 13, color: kNxText)),
            ),
          ],
        ),
      );

  Widget _card({required String title, required List<Widget> children}) => Container(
        margin: const EdgeInsets.only(bottom: 14),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: kNxPanel,
          borderRadius: BorderRadius.circular(18),
          border: Border.all(color: kNxLine),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(title, style: const TextStyle(fontWeight: FontWeight.bold, color: kNxGold2)),
            const SizedBox(height: 10),
            ...children,
          ],
        ),
      );

  @override
  Widget build(BuildContext context) => Directionality(
        textDirection: TextDirection.rtl,
        child: Scaffold(
          backgroundColor: kNxBg,
          appBar: AppBar(title: const Text('الإعدادات')),
          body: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              if (note != null)
                Container(
                  margin: const EdgeInsets.only(bottom: 12),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: noteIsError ? const Color(0xFF2A1416) : const Color(0xFF10241C),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(note!,
                      style: TextStyle(
                          fontSize: 12,
                          color: noteIsError ? const Color(0xFFFFB4AB) : const Color(0xFF9BE3B8))),
                ),
              _card(title: 'حسابي', children: [
                _row('الاسم', widget.session.name),
                _row('المعرّف', widget.session.deviceId.isEmpty ? '—' : widget.session.deviceId),
                _row('الخطة', widget.session.isPro ? 'برو' : 'مجاني'),
                _row(
                  'الاستخدام النهاردة',
                  widget.session.isPro
                      ? 'بلا حدود'
                      : '${widget.session.usedToday} / ${widget.session.dailyLimit}',
                ),
              ]),
              _card(title: 'الخادم', children: [
                TextField(
                  controller: serverField,
                  textDirection: TextDirection.ltr,
                  decoration: const InputDecoration(labelText: 'عنوان الخادم', isDense: true),
                ),
                const SizedBox(height: 10),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    onPressed: busy ? null : _saveServer,
                    child: const Text('اتصال وحفظ'),
                  ),
                ),
              ]),
              _card(title: widget.session.hasPassword ? 'تسجيل الدخول' : 'كلمة السر', children: [
                TextField(
                  controller: passwordField,
                  obscureText: true,
                  decoration: InputDecoration(
                    labelText: widget.session.hasPassword ? 'كلمة السر' : 'كلمة سر جديدة (8 حروف+)',
                    isDense: true,
                  ),
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: FilledButton(
                        onPressed: busy ? null : _savePassword,
                        child: Text(widget.session.hasPassword ? 'تغيير كلمة السر' : 'حفظ كلمة السر'),
                      ),
                    ),
                    if (widget.session.hasPassword) ...[
                      const SizedBox(width: 8),
                      Expanded(
                        child: OutlinedButton(
                          onPressed: busy ? null : _login,
                          child: const Text('تسجيل دخول'),
                        ),
                      ),
                    ],
                  ],
                ),
                const SizedBox(height: 8),
                const Text('كلمة السر بتتحفظ مشفّرة على الخادم، ومش بتظهر في التطبيق.',
                    style: TextStyle(fontSize: 11, color: kNxMuted)),
              ]),
              _card(title: 'ذاكرة الوكيل عني', children: [
                Text(
                  memoryCount == null
                      ? 'بنجهّز الذاكرة…'
                      : (memoryCount == 0
                          ? 'لسه مفيش حاجة متخزنة. الوكيل بيفتكر طلباتك القديمة عشان يكمّل من غير ما تعيد.'
                          : 'فاكر $memoryCount حاجة عنك من محادثاتك السابقة.'),
                  style: const TextStyle(fontSize: 12, color: kNxMuted),
                ),
                const SizedBox(height: 10),
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton.icon(
                    onPressed: busy || memoryCount == null || memoryCount == 0 ? null : _clearMemory,
                    icon: const Icon(Icons.psychology_alt_outlined, size: 18),
                    label: const Text('امسح ذاكرة الوكيل عني'),
                  ),
                ),
              ]),
              _card(title: 'بياناتي', children: [
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton.icon(
                    onPressed: busy ? null : _deleteAccount,
                    icon: const Icon(Icons.delete_forever_outlined, size: 18),
                    style: OutlinedButton.styleFrom(foregroundColor: const Color(0xFFFFB4AB)),
                    label: const Text('حذف حسابي وكل بياناتي'),
                  ),
                ),
              ]),
              Center(
                child: Text('NEXORA AI · $kNxVersionLabel',
                    style: const TextStyle(fontSize: 11, color: kNxMuted)),
              ),
            ],
          ),
        ),
      );
}
