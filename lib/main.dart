import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:url_launcher/url_launcher.dart';

import 'src/admin_page.dart';
import 'src/nexora_api.dart';

void main() => runApp(const NexoraApp());

const bg = Color(0xFF080B12);
const panel = Color(0xFF111827);
const accent = Color(0xFF48D9D0);
const accentFaint = Color(0x2E48D9D0);
const white05 = Color(0x0DFFFFFF);
const white12 = Color(0x1FFFFFFF);
const bannerBg = Color(0xFF10252B);
const bannerText = Color(0xFFB9E9E5);

/// Set at build time: --dart-define=API_BASE_URL=https://your-server
/// Falls back to the Android emulator loopback when nothing is defined.
const String defaultServerUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'https://nexora-api-d0adb95f.reverhost.com',
);

InputDecoration nexoraInput({String? label, String? hint}) =>
    InputDecoration(
      filled: true,
      fillColor: panel,
      labelText: label,
      hintText: hint,
      contentPadding:
          const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(18),
        borderSide: BorderSide.none,
      ),
    );

class NexoraApp extends StatelessWidget {
  const NexoraApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        debugShowCheckedModeBanner: false,
        title: 'NEXORA AI',
        theme: ThemeData(
          brightness: Brightness.dark,
          scaffoldBackgroundColor: bg,
          colorScheme: const ColorScheme.dark(primary: accent, surface: panel),
        ),
        home: const ChatPage(),
      );
}

class ChatItem {
  final String role, text;
  final List<String> steps;
  final List<SourceLink> sources;
  ChatItem(this.role, this.text, [this.steps = const [], this.sources = const []]);
}

class ChatPage extends StatefulWidget {
  const ChatPage({super.key});

  @override
  State<ChatPage> createState() => _ChatPageState();
}

class _ChatPageState extends State<ChatPage> {
  static const _prefsKey = 'nexora_server_url';

  final controller = TextEditingController();
  final scroll = ScrollController();
  final serverField = TextEditingController();
  final items = <ChatItem>[
    ChatItem(
      'assistant',
      'أهلًا بيك في NEXORA AI ✨\n'
          'اكتب المهمة اللي عايزني أساعدك فيها.\n'
          'من ⚙️ فوق تقدر تحدد عنوان الخادم وتختبر الاتصال.',
    ),
  ];

  String server = defaultServerUrl;
  bool loading = false;

  @override
  void initState() {
    super.initState();
    _loadServer();
  }

  Future<void> _loadServer() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final saved = prefs.getString(_prefsKey)?.trim();
      if (!mounted) return;
      if (saved != null && saved.isNotEmpty) {
        setState(() => server = NexoraApi.normalizeBaseUrl(saved));
      }
    } catch (_) {
      // preferences are a convenience; never block the UI on them
    }
  }

  Future<void> _persistServer(String value) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_prefsKey, value);
    } catch (_) {
      // ignore: the in-memory value still works for this session
    }
  }

  List<Map<String, String>> _history() {
    final start = items.length > 13 ? items.length - 13 : 0;
    final recent = items.sublist(start);
    // the last item is the message just added by send()
    final trimmed = recent.length > 1
        ? recent.sublist(0, recent.length - 1)
        : <ChatItem>[];
    return trimmed
        .where((e) => e.text.trim().isNotEmpty)
        .map((e) => {'role': e.role, 'content': e.text})
        .toList();
  }

  Future<void> send() async {
    final message = controller.text.trim();
    if (message.isEmpty || loading) return;
    controller.clear();
    setState(() {
      items.add(ChatItem('user', message));
      loading = true;
    });
    _scrollDown();

    final history = _history();
    final api = NexoraApi(baseUrl: server);
    try {
      final reply = await api.runAgent(message: message, history: history);
      if (!mounted) return;
      setState(() => items.add(
            ChatItem('assistant', reply.reply, reply.steps, reply.sources),
          ));
    } catch (error) {
      if (!mounted) return;
      setState(() => items.add(ChatItem('assistant', _errorText(error))));
    } finally {
      api.close();
      if (mounted) setState(() => loading = false);
      _scrollDown();
    }
  }

  String _errorText(Object error) {
    if (error is NexoraTimeoutException) {
      return 'الخادم خد وقت أطول من اللازم (${error.seconds} ثانية).\nجرّب تاني.';
    }
    if (error is NexoraNetworkException) {
      return 'مش قادر أوصل للخادم على:\n$server\n\n'
          'اتأكد إن الخادم شغال، وإن العنوان صح من ⚙️ الإعدادات.';
    }
    if (error is NexoraHttpException) {
      final hint = _httpHint(error.statusCode);
      return 'الخادم رد بخطأ ${error.statusCode}'
          '${hint.isEmpty ? '' : ' — $hint'}.';
    }
    if (error is NexoraFormatException) {
      return 'رد الخادم غير مفهوم. اتأكد إن العنوان بيشاور على NEXORA API.';
    }
    return 'حصل خطأ غير متوقع. جرّب تاني.';
  }

  String _httpHint(int code) {
    switch (code) {
      case 422:
        return 'الطلب غير مكتمل';
      case 429:
        return 'عدد الطلبات كتير، استنى دقيقة';
      case 500:
        return 'خطأ داخلي في الخادم';
      case 502:
        return 'الخادم رجّع رد فاضي';
      case 504:
        return 'الخادم خد وقت طويل';
      default:
        return '';
    }
  }

  void _scrollDown() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (scroll.hasClients) {
        scroll.animateTo(
          scroll.position.maxScrollExtent,
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _openSource(String url) async {
    final uri = Uri.tryParse(url);
    if (uri == null) return;
    final ok = await launchUrl(uri, mode: LaunchMode.externalApplication);
    if (!ok && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('مش قادر أفتح الرابط: $url')),
      );
    }
  }

  Future<void> _openAdmin() async {
    await Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => AdminPage(server: server),
      ),
    );
  }

  Future<void> settings() async {
    serverField.text = server;
    var status = '';
    var testing = false;
    var failed = false;

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setDialogState) {
          void update(VoidCallback change) {
            if (!dialogContext.mounted) return;
            setDialogState(change);
          }

          Future<void> runTest() async {
            update(() {
              testing = true;
              failed = false;
              status = 'بيحاول يتصل...';
            });
            final api = NexoraApi(
              baseUrl: NexoraApi.normalizeBaseUrl(serverField.text),
              timeout: const Duration(seconds: 15),
            );
            try {
              final info = await api.health();
              update(() {
                status = 'تمام ✅ ${info.app} — الوضع: ${info.mode}';
                failed = false;
              });
            } catch (error) {
              update(() {
                status = 'فشل ❌ ${_errorText(error)}';
                failed = true;
              });
            } finally {
              api.close();
              update(() => testing = false);
            }
          }

          return AlertDialog(
            backgroundColor: panel,
            title: const Text('إعدادات الاتصال'),
            content: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextField(
                  controller: serverField,
                  textDirection: TextDirection.ltr,
                  keyboardType: TextInputType.url,
                  decoration: nexoraInput(
                    label: 'عنوان الخادم',
                    hint: 'https://your-server.example',
                  ),
                ),
                const SizedBox(height: 12),
                if (status.isNotEmpty)
                  Text(
                    status,
                    style: TextStyle(
                      fontSize: 12,
                      color: failed ? const Color(0xFFFF8A80) : bannerText,
                    ),
                  ),
              ],
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(dialogContext),
                child: const Text('إلغاء'),
              ),
              TextButton(
                onPressed: testing ? null : runTest,
                child: Text(testing ? 'بيختبر...' : 'اختبار الاتصال'),
              ),
              FilledButton(
                onPressed: () async {
                  final value = NexoraApi.normalizeBaseUrl(serverField.text);
                  Navigator.pop(dialogContext);
                  setState(() => server = value);
                  await _persistServer(value);
                },
                child: const Text('حفظ'),
              ),
            ],
          );
        },
      ),
    );
  }

  @override
  void dispose() {
    controller.dispose();
    scroll.dispose();
    serverField.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Directionality(
        textDirection: TextDirection.rtl,
        child: Scaffold(
          appBar: AppBar(
            backgroundColor: bg,
            titleSpacing: 16,
            title: const Row(
              children: [
                Icon(Icons.auto_awesome, color: accent),
                SizedBox(width: 9),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'NEXORA AI',
                      style: TextStyle(
                        fontWeight: FontWeight.w800,
                        letterSpacing: 1.2,
                      ),
                    ),
                    Text(
                      'YOUR AI AGENT',
                      style: TextStyle(
                        fontSize: 9,
                        color: Colors.white54,
                        letterSpacing: 2,
                      ),
                    ),
                  ],
                ),
              ],
            ),
            actions: [
              IconButton(
                tooltip: 'لوحة الإدارة',
                onPressed: _openAdmin,
                icon: const Icon(Icons.shield_outlined),
              ),
              IconButton(
                onPressed: settings,
                icon: const Icon(Icons.tune_rounded),
              ),
              const SizedBox(width: 4),
            ],
          ),
          body: Column(
            children: [
              InkWell(
                onTap: settings,
                child: Container(
                  margin: const EdgeInsets.fromLTRB(14, 4, 14, 10),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: bannerBg,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: accentFaint),
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.bolt, color: accent, size: 18),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'الخادم: $server',
                          textDirection: TextDirection.ltr,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontSize: 12,
                            color: bannerText,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              Expanded(
                child: ListView.builder(
                  controller: scroll,
                  padding: const EdgeInsets.fromLTRB(14, 8, 14, 16),
                  itemCount: items.length + (loading ? 1 : 0),
                  itemBuilder: (context, i) {
                    if (loading && i == items.length) {
                      return const Align(
                        alignment: Alignment.centerRight,
                        child: Padding(
                          padding: EdgeInsets.all(12),
                          child: CircularProgressIndicator(
                            strokeWidth: 2,
                            color: accent,
                          ),
                        ),
                      );
                    }
                    final item = items[i];
                    final user = item.role == 'user';
                    return Align(
                      alignment:
                          user ? Alignment.centerLeft : Alignment.centerRight,
                      child: Container(
                        constraints: BoxConstraints(
                          maxWidth: MediaQuery.of(context).size.width * .86,
                        ),
                        margin: const EdgeInsets.symmetric(vertical: 6),
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          color: user ? const Color(0xFF17343A) : panel,
                          borderRadius: BorderRadius.circular(18),
                          border: Border.all(
                            color: user ? accentFaint : white05,
                          ),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              user ? 'أنت' : 'NEXORA',
                              style: TextStyle(
                                color: user ? accent : Colors.white70,
                                fontWeight: FontWeight.bold,
                                fontSize: 11,
                              ),
                            ),
                            const SizedBox(height: 7),
                            SelectableText(
                              item.text,
                              style: const TextStyle(
                                fontSize: 14,
                                height: 1.55,
                              ),
                            ),
                            if (item.steps.isNotEmpty) ...[
                              const SizedBox(height: 10),
                              const Divider(color: white12),
                              ...item.steps.map(
                                (s) => Padding(
                                  padding: const EdgeInsets.only(top: 4),
                                  child: Row(
                                    children: [
                                      const Icon(
                                        Icons.check_circle_outline,
                                        size: 14,
                                        color: accent,
                                      ),
                                      const SizedBox(width: 6),
                                      Expanded(
                                        child: Text(
                                          s,
                                          style: const TextStyle(
                                            fontSize: 11,
                                            color: Colors.white60,
                                          ),
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ),
                            ],
                            if (item.sources.isNotEmpty) ...[
                              const SizedBox(height: 10),
                              const Divider(color: white12),
                              const Text(
                                'المصادر',
                                style: TextStyle(
                                  fontSize: 11,
                                  color: Colors.white54,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                              const SizedBox(height: 4),
                              ...item.sources.map(
                                (src) => InkWell(
                                  onTap: () => _openSource(src.url),
                                  child: Padding(
                                    padding: const EdgeInsets.symmetric(vertical: 4),
                                    child: Row(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        const Icon(Icons.link_rounded, size: 14, color: accent),
                                        const SizedBox(width: 6),
                                        Expanded(
                                          child: Column(
                                            crossAxisAlignment: CrossAxisAlignment.start,
                                            children: [
                                              Text(
                                                src.title,
                                                style: const TextStyle(
                                                  fontSize: 12,
                                                  color: Colors.white,
                                                  decoration: TextDecoration.underline,
                                                ),
                                              ),
                                              Text(
                                                src.url,
                                                textDirection: TextDirection.ltr,
                                                maxLines: 1,
                                                overflow: TextOverflow.ellipsis,
                                                style: const TextStyle(
                                                  fontSize: 10,
                                                  color: Colors.white38,
                                                ),
                                              ),
                                            ],
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                ),
                              ),
                            ],
                          ],
                        ),
                      ),
                    );
                  },
                ),
              ),
              SafeArea(
                top: false,
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(12, 8, 12, 12),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      Expanded(
                        child: TextField(
                          controller: controller,
                          minLines: 1,
                          maxLines: 5,
                          textInputAction: TextInputAction.send,
                          onSubmitted: (_) => send(),
                          decoration: nexoraInput(hint: 'اطلب أي مهمة...'),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Container(
                        decoration: const BoxDecoration(
                          color: accent,
                          shape: BoxShape.circle,
                        ),
                        child: IconButton(
                          onPressed: loading ? null : send,
                          icon: const Icon(
                            Icons.arrow_upward_rounded,
                            color: bg,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      );
}
