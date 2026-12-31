import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';

import 'chat_store.dart';
import 'nexora_api.dart';
import 'theme.dart';

/// Plan cards + manual payment flow (Vodafone Cash / USDT), ChatGPT style.
class PlansPage extends StatefulWidget {
  const PlansPage({
    super.key,
    required this.server,
    required this.session,
    required this.onChanged,
  });

  final String server;
  final SessionLike session;
  final VoidCallback onChanged;

  @override
  State<PlansPage> createState() => _PlansPageState();
}

class _PlansPageState extends State<PlansPage> {
  bool yearly = false;
  bool loading = true;
  String? error;
  Map<String, dynamic> plans = const {};
  Map<String, dynamic>? lastRequest;
  String? imageB64;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final api = NexoraApi(baseUrl: widget.server);
    try {
      plans = await api.plans();
      await widget.session.refresh(api);
      if (!mounted) return;
      setState(() {
        loading = false;
        error = null;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        loading = false;
        error = 'مش قادر أوصل للخادم. اتأكد من الاتصال وجرب تاني.';
      });
    } finally {
      api.close();
    }
  }

  int get _price {
    final pro = (plans['pro'] as Map?) ?? const {};
    final base = (pro['price'] as num?)?.toInt() ?? 100;
    return yearly ? base * 10 : base;
  }

  String get _currency {
    final pro = (plans['pro'] as Map?) ?? const {};
    return (pro['currency'] ?? 'EGP').toString();
  }

  List<String> get _methods {
    final list = plans['payment_methods'];
    if (list is List && list.isNotEmpty) return list.map((m) => m.toString()).toList();
    return const ['فودافون كاش', 'USDT'];
  }

  Future<void> _pickImage() async {
    try {
      final picked = await ImagePicker().pickImage(
        source: ImageSource.gallery,
        maxWidth: 1200,
        imageQuality: 70,
      );
      if (picked == null) return;
      final bytes = await picked.readAsBytes();
      final b64 = 'data:image/jpeg;base64,${base64Encode(bytes)}';
      if (!mounted) return;
      setState(() => imageB64 = b64);
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('مش قادر أفتح الصور. جرّب تاني.')),
      );
    }
  }

  Future<void> _send(String method) async {
    if (widget.session.userId.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('محتاج حساب الأول — سجّل من الإعدادات.')),
      );
      return;
    }
    setState(() => loading = true);
    final api = NexoraApi(baseUrl: widget.server);
    try {
      final data = await api.requestPayment(
        userId: widget.session.userId,
        method: method,
        note: 'اشتراك ${yearly ? 'سنوي' : 'شهري'} — ${widget.session.name}',
        image: imageB64 ?? '',
        token: widget.session.token,
      );
      if (!mounted) return;
      setState(() {
        lastRequest = Map<String, dynamic>.from(data['payment'] as Map? ?? {});
        imageB64 = null;
      });
      widget.onChanged();
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('تم إرسال الطلب — قيد المراجعة.')),
      );
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('الإرسال فشل. جرّب تاني.')),
      );
    } finally {
      api.close();
      if (mounted) setState(() => loading = false);
    }
  }

  Widget _card({
    required String title,
    required String subtitle,
    required List<String> features,
    required bool active,
    String? price,
    VoidCallback? onTap,
  }) {
    return Container(
      margin: const EdgeInsets.only(bottom: 14),
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        gradient: const LinearGradient(colors: [kNxPanel, Color(0xFF0B111A)]),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: active ? kNxGold : kNxLine, width: active ? 1.6 : 1),
        boxShadow: active
            ? [BoxShadow(color: kNxGold.withValues(alpha: .18), blurRadius: 26, offset: const Offset(0, 8))]
            : null,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(title,
                    style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold, color: kNxText)),
              ),
              if (price != null)
                Text(price, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: kNxGold2)),
            ],
          ),
          const SizedBox(height: 4),
          Text(subtitle, style: const TextStyle(fontSize: 12, color: kNxMuted)),
          const SizedBox(height: 12),
          ...features.map((f) => Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Icon(Icons.check_rounded, size: 16, color: kNxGold),
                    const SizedBox(width: 8),
                    Expanded(child: Text(f, style: const TextStyle(fontSize: 13, color: kNxText))),
                  ],
                ),
              )),
          if (onTap != null) ...[
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                style: FilledButton.styleFrom(
                  backgroundColor: kNxGold,
                  foregroundColor: const Color(0xFF1A1408),
                  padding: const EdgeInsets.symmetric(vertical: 14),
                ),
                onPressed: loading ? null : onTap,
                child: Text(active ? 'خطتك الحالية' : 'ترقية إلى برو'),
              ),
            ),
          ],
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        backgroundColor: kNxBg,
        appBar: AppBar(backgroundColor: kNxBg, title: const Text('الخطط والاشتراك')),
        body: loading && plans.isEmpty
            ? const Center(child: CircularProgressIndicator(color: kNxGold))
            : ListView(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 28),
                children: [
                  if (error != null)
                    Container(
                      padding: const EdgeInsets.all(14),
                      margin: const EdgeInsets.only(bottom: 14),
                      decoration: BoxDecoration(
                        color: const Color(0xFF2A1416),
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: const Color(0xFF5A2A2E)),
                      ),
                      child: Text(error!, style: const TextStyle(color: Color(0xFFFFB4AB))),
                    ),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      ChoiceChip(
                        label: const Text('شهري'),
                        selected: !yearly,
                        onSelected: (_) => setState(() => yearly = false),
                      ),
                      const SizedBox(width: 10),
                      ChoiceChip(
                        label: const Text('سنوي — شهرين مجانًا'),
                        selected: yearly,
                        onSelected: (_) => setState(() => yearly = true),
                      ),
                    ],
                  ),
                  const SizedBox(height: 16),
                  _card(
                    title: widget.session.isPro ? 'برو (خطتك)' : 'برو',
                    subtitle: yearly ? 'يُدفع مرة كل سنة' : 'يُدفع كل شهر',
                    price: '$_price $_currency',
                    active: widget.session.isPro,
                    features: const [
                      'رسايل بلا حدود',
                      'أدوات الوكيل كاملة (بحث، ملفات، مشاريع)',
                      'أولوية في الردود',
                      'دعم مباشر من المالك',
                    ],
                    onTap: widget.session.isPro ? null : () => _sheet(),
                  ),
                  _card(
                    title: 'مجاني',
                    subtitle: 'خطتك الحالية لو مش مشترك',
                    active: !widget.session.isPro,
                    features: [
                      '${widget.session.dailyLimit} رسالة كل يوم',
                      'بحث على الإنترنت بمصادر',
                      'سجل محادثات محفوظ على جهازك',
                    ],
                  ),
                  if (lastRequest != null) _pendingCard(),
                  const SizedBox(height: 8),
                  const Text('الدفع يدوي: تحويل فودافون كاش أو USDT، وبعد المراجعة بيتفعّل برو على حسابك.',
                      style: TextStyle(fontSize: 12, color: kNxMuted)),
                ],
              ),
      );

  Widget _pendingCard() => Container(
        margin: const EdgeInsets.only(bottom: 14),
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: kNxPanel,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: kNxGold.withValues(alpha: .4)),
        ),
        child: Row(
          children: [
            const Icon(Icons.hourglass_bottom_rounded, color: kNxGold),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                'طلب ${lastRequest?['method'] ?? ''} بمبلغ ${lastRequest?['amount'] ?? ''} — قيد المراجعة',
                style: const TextStyle(fontSize: 13, color: kNxText),
              ),
            ),
          ],
        ),
      );

  void _sheet() {
    showModalBottomSheet<void>(
      context: context,
      backgroundColor: kNxPanel,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(22))),
      builder: (context) => Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('طريقة الدفع', style: TextStyle(fontSize: 17, fontWeight: FontWeight.bold, color: kNxText)),
            const SizedBox(height: 6),
            Text('المبلغ: $_price $_currency', style: const TextStyle(color: kNxGold2)),
            const SizedBox(height: 14),
            ..._methods.map((method) => Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Row(
                    children: [
                      Expanded(
                        child: OutlinedButton(
                          onPressed: () {
                            Navigator.pop(context);
                            _send(method);
                          },
                          child: Text(method),
                        ),
                      ),
                    ],
                  ),
                )),
            const Divider(color: kNxLine),
            const SizedBox(height: 6),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: _pickImage,
                    icon: const Icon(Icons.image_outlined, size: 18),
                    label: Text(imageB64 == null ? 'إرفاق صورة التحويل' : 'الصورة اتحددت ✓'),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            const Text('الصورة اختيارية، بس بتسرّع التفعيل.', style: TextStyle(fontSize: 11, color: kNxMuted)),
          ],
        ),
      ),
    );
  }
}
