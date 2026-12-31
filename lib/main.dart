import 'dart:async';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:speech_to_text/speech_to_text.dart';
import 'package:url_launcher/url_launcher.dart';

import 'src/admin_page.dart';
import 'src/chat_store.dart';
import 'src/nexora_api.dart';
import 'src/plans_page.dart';
import 'src/settings_page.dart';
import 'src/theme.dart';

/// Set at build time: --dart-define=API_BASE_URL=https://your-server
const String defaultServerUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'https://nexora-api-d0adb95f.reverhost.com',
);

void main() => runApp(const NexoraApp());

class NexoraApp extends StatelessWidget {
  const NexoraApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'NEXORA AI',
        debugShowCheckedModeBanner: false,
        theme: nexoraTheme(),
        home: const HomePage(),
      );
}

class HomePage extends StatefulWidget {
  const HomePage({super.key});

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  final controller = TextEditingController();
  final scroll = ScrollController();

  ChatStore store = ChatStore();
  Session session = Session();
  Conversation? current;
  String server = defaultServerUrl;
  bool booting = true;
  bool sending = false;
  String? error;

  final speech = SpeechToText();
  final tts = FlutterTts();
  bool listening = false;
  String? attachmentName;
  String? attachmentText;
  bool uploading = false;

  @override
  void initState() {
    super.initState();
    _boot();
  }

  Future<void> _boot() async {
    store = await ChatStore.load();
    session = await Session.load();
    if (store.conversations.isEmpty) {
      store.create();
    }
    current = store.conversations.first;
    if (!mounted) return;
    setState(() => booting = false);
    _syncAccount();
  }

  Future<void> _syncAccount() async {
    final api = NexoraApi(baseUrl: server);
    try {
      await session.ensure(api);
      if (!mounted) return;
      setState(() {});
    } catch (_) {
      // offline is fine: the chat screen shows the error when you send
    } finally {
      api.close();
    }
  }

  void _newChat() {
    final conversation = store.create();
    store.persist();
    setState(() {
      current = conversation;
      error = null;
    });
    Navigator.of(context).maybePop();
  }

  void _open(Conversation conversation) {
    setState(() {
      current = conversation;
      error = null;
    });
    Navigator.of(context).maybePop();
  }

  Future<void> _delete(Conversation conversation) async {
    store.remove(conversation.id);
    if (store.conversations.isEmpty) store.create();
    await store.persist();
    if (!mounted) return;
    setState(() => current = store.conversations.first);
  }

  List<Map<String, String>> _history(Conversation conversation) {
    final recent = conversation.messages.length > 13
        ? conversation.messages.sublist(conversation.messages.length - 13)
        : conversation.messages;
    final trimmed = recent.length > 1 ? recent.sublist(0, recent.length - 1) : <Map<String, dynamic>>[];
    return trimmed
        .where((m) => (m['text'] ?? '').toString().trim().isNotEmpty)
        .map((m) => {'role': (m['role'] ?? 'user').toString(), 'content': (m['text'] ?? '').toString()})
        .toList();
  }

  Future<void> _send({String? retryText}) async {
    final conversation = current;
    if (conversation == null || sending) return;
    final text = (retryText ?? controller.text).trim();
    if (text.isEmpty) return;
    if (retryText == null) controller.clear();

    setState(() {
      sending = true;
      error = null;
      conversation.messages.add({'role': 'user', 'text': text});
      if (conversation.title == 'محادثة جديدة') {
        conversation.title = text.length > 32 ? '${text.substring(0, 32)}…' : text;
      }
    });
    store.touch(conversation);
    _scrollDown();

    final api = NexoraApi(baseUrl: server);
    try {
      final placeholder = <String, dynamic>{'role': 'assistant', 'text': ''};
      if (mounted) setState(() => conversation.messages.add(placeholder));
      final reply = await api.runAgentStream(
        message: text,
        history: _history(conversation),
        attachmentText: attachmentText,
        token: session.token.isEmpty ? null : session.token,
        onDelta: (delta) {
          if (!mounted) return;
          setState(() {
            placeholder['text'] = (placeholder['text'] as String? ?? '') + delta;
          });
          _scrollDown();
        },
      );
      if (!mounted) return;
      setState(() {
        placeholder['text'] = reply.reply;
        placeholder['steps'] = reply.steps;
        placeholder['sources'] = reply.sources.map((s) => {'title': s.title, 'url': s.url}).toList();
      });
      await _syncAccount();
    } catch (e) {
      if (!mounted) return;
      final message = _errorText(e);
      setState(() {
        error = message;
        conversation.messages.add({'role': 'assistant', 'text': message, 'failed': true});
      });
    } finally {
      api.close();
      if (mounted) {
        setState(() {
          attachmentName = null;
          attachmentText = null;
        });
      }
      await store.persist();
      if (mounted) setState(() => sending = false);
      _scrollDown();
    }
  }

  String _errorText(Object e) {
    if (e is NexoraTimeoutException) return 'الخادم خد وقت أطول من اللازم. جرّب تاني.';
    if (e is NexoraNetworkException) return 'مش قادر أوصل للخادم على:\n$server';
    if (e is NexoraHttpException) {
      if (e.statusCode == 402) {
        return 'خلصت رسايل النهاردة في الخطة المجانية. رقّي لبرو من «الخطط» وكمل بلا حدود.';
      }
      if (e.statusCode == 429) return 'بتبعت بسرعة زيادة. استنى شوية وجرب تاني.';
      if (e.statusCode == 401) return 'الجلسة انتهت. افتح الإعدادات وسجّل الدخول تاني.';
      return 'الخادم رد بخطأ ${e.statusCode}.';
    }
    return 'حصل خطأ غير متوقع. جرّب تاني.';
  }

  void _scrollDown() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!scroll.hasClients) return;
      scroll.animateTo(scroll.position.maxScrollExtent + 200,
          duration: const Duration(milliseconds: 260), curve: Curves.easeOut);
    });
  }

  Future<void> _openPlans() async {
    await Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => PlansPage(server: server, session: session, onChanged: () => setState(() {})),
    ));
    if (mounted) setState(() {});
  }

  Future<void> _openSettings() async {
    final result = await Navigator.of(context).push<String>(MaterialPageRoute<String>(
      builder: (_) => SettingsPage(server: server, session: session),
    ));
    if (!mounted) return;
    if (result != null && result.isNotEmpty && result != server) {
      server = result;
      await _syncAccount();
    }
    setState(() {});
  }

  Future<void> _openAdmin() async {
    await Navigator.of(context).push(MaterialPageRoute<void>(
      builder: (_) => AdminPage(server: server),
    ));
  }

  Future<void> _pickFile() async {
    try {
      final picked = await FilePicker.platform.pickFiles(withData: true, allowMultiple: false);
      final file = picked?.files.single;
      if (file == null) return;
      final bytes = file.bytes;
      if (bytes == null) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('مش قادر أقرأ الملف ده. جرّب ملف تاني.')),
          );
        }
        return;
      }
      setState(() => uploading = true);
      final api = NexoraApi(baseUrl: server);
      try {
        final data = await api.uploadFile(
          name: file.name,
          mime: _mimeFor(file.name),
          bytes: bytes,
        );
        final text = (data['text'] ?? '').toString();
        if (!mounted) return;
        setState(() {
          attachmentName = file.name;
          attachmentText = text;
        });
        if (text.isEmpty) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('الملف اترفع بس مفيهوش نص أقراه.')),
          );
        }
      } finally {
        api.close();
        if (mounted) setState(() => uploading = false);
      }
    } catch (_) {
      if (!mounted) return;
      setState(() => uploading = false);
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('رفع الملف فشل. جرّب تاني.')),
      );
    }
  }

  String _mimeFor(String name) {
    final lower = name.toLowerCase();
    if (lower.endsWith('.pdf')) return 'application/pdf';
    if (lower.endsWith('.png')) return 'image/png';
    if (lower.endsWith('.jpg') || lower.endsWith('.jpeg')) return 'image/jpeg';
    if (lower.endsWith('.json')) return 'application/json';
    return 'text/plain';
  }

  void _voiceHint(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _toggleListen() async {
    if (listening) {
      try {
        await speech.stop();
      } catch (_) {
        // stopping twice is harmless
      }
      if (mounted) setState(() => listening = false);
      return;
    }
    bool available = false;
    try {
      available = await speech.initialize(
        onStatus: (status) {
          if (!mounted) return;
          if (status == 'done' || status == 'notListening') setState(() => listening = false);
        },
        onError: (error) {
          if (!mounted) return;
          setState(() => listening = false);
          _voiceHint('التسجيل وقف: ${error.errorMsg}. جرّب تاني.');
        },
      );
    } catch (_) {
      available = false;
    }
    if (!available) {
      _voiceHint('التعرف على الكلام مش متاح على الجهاز ده. تقدر تكتب عادي، أو فعّل خدمة الصوت العربية من إعدادات أندرويد.');
      if (mounted) setState(() => listening = false);
      return;
    }
    if (mounted) setState(() => listening = true);
    try {
      await speech.listen(
        localeId: 'ar_EG',
        listenFor: const Duration(seconds: 60),
        pauseFor: const Duration(seconds: 3),
        onResult: (result) {
          if (!mounted) return;
          controller.text = result.recognizedWords;
          controller.selection = TextSelection.fromPosition(
            TextPosition(offset: controller.text.length),
          );
        },
      );
    } catch (_) {
      if (mounted) setState(() => listening = false);
      _voiceHint('مقدرتش أبدأ التسجيل. اتأكد إن الميكروفون مسموح من إعدادات التطبيق.');
    }
  }

  Future<void> _speak(String text) async {
    try {
      final ok = await tts.isLanguageAvailable('ar-EG');
      if (ok == false) {
        _voiceHint('اللغة العربية مش متحمّلة على الجهاز. نزّلها من إعدادات أندرويد ← اللغة والصوت.');
        return;
      }
      await tts.setLanguage('ar-EG');
      await tts.setSpeechRate(0.5);
      await tts.speak(text);
    } catch (_) {
      _voiceHint('الصوت مش متاح على الجهاز ده. تقدر تقرا الرد عادي.');
    }
  }

  @override
  void dispose() {
    controller.dispose();
    scroll.dispose();
    speech.stop();
    tts.stop();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (booting) {
      return const Scaffold(body: Center(child: CircularProgressIndicator(color: kNxGold)));
    }
    final conversation = current ?? store.conversations.first;
    return Directionality(
      textDirection: TextDirection.rtl,
      child: Scaffold(
        backgroundColor: kNxBg,
        drawer: _drawer(),
        appBar: AppBar(
          titleSpacing: 4,
          title: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                conversation.title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
              ),
              Text(
                session.isPro
                    ? 'برو · بلا حدود'
                    : 'مجاني · فاضل ${session.remaining} رسالة النهاردة',
                style: const TextStyle(fontSize: 10, color: kNxMuted),
              ),
            ],
          ),
          actions: [
            IconButton(
              tooltip: 'محادثة جديدة',
              onPressed: _newChat,
              icon: const Icon(Icons.add_comment_outlined),
            ),
            IconButton(
              tooltip: 'الخطط',
              onPressed: _openPlans,
              icon: const Icon(Icons.workspace_premium_outlined),
            ),
          ],
        ),
        body: Column(
          children: [
            Expanded(
              child: conversation.messages.isEmpty
                  ? _emptyState()
                  : ListView.builder(
                      controller: scroll,
                      padding: const EdgeInsets.fromLTRB(14, 10, 14, 16),
                      itemCount: conversation.messages.length + (sending ? 1 : 0),
                      itemBuilder: (context, i) {
                        if (sending && i == conversation.messages.length) {
                          return const _TypingBubble();
                        }
                        return _bubble(conversation.messages[i], conversation);
                      },
                    ),
            ),
            _composer(),
          ],
        ),
      ),
    );
  }

  Widget _emptyState() => Center(
        child: Padding(
          padding: const EdgeInsets.all(28),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                padding: const EdgeInsets.all(18),
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  gradient: const LinearGradient(colors: [kNxGold2, kNxGold]),
                  boxShadow: [BoxShadow(color: kNxGold.withValues(alpha: .3), blurRadius: 30)],
                ),
                child: const Icon(Icons.auto_awesome, color: Color(0xFF1A1408), size: 30),
              ),
              const SizedBox(height: 18),
              const Text('إيه اللي تحبه النهاردة؟',
                  style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold, color: kNxText)),
              const SizedBox(height: 8),
              const Text('اسأل، ابحث، أو خلّيني أنفّذ مهمة — ومع كل رد هتلاقي المصادر.',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 13, color: kNxMuted)),
              const SizedBox(height: 6),
              Text(kNxVersionLabel,
                  style: const TextStyle(fontSize: 10, color: kNxMuted)),
              const SizedBox(height: 22),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                alignment: WrapAlignment.center,
                children: [
                  for (final prompt in const [
                    'ابحث عن أحدث إصدار من FastAPI',
                    'اكتبلي خطة مذاكرة أسبوع',
                    'لخّصلي أخبار التكنولوجيا النهاردة',
                  ])
                    ActionChip(
                      backgroundColor: kNxPanel,
                      side: const BorderSide(color: kNxLine),
                      label: Text(prompt, style: const TextStyle(fontSize: 12, color: kNxText)),
                      onPressed: () {
                        controller.text = prompt;
                        _send();
                      },
                    ),
                ],
              ),
            ],
          ),
        ),
      );

  Widget _bubble(Map<String, dynamic> message, Conversation conversation) {
    final isUser = (message['role'] ?? 'user') == 'user';
    final text = (message['text'] ?? '').toString();
    final steps = ((message['steps'] as List?) ?? []).map((s) => s.toString()).toList();
    final sources = ((message['sources'] as List?) ?? []).whereType<Map>().toList();
    final failed = message['failed'] == true;

    return Align(
      alignment: isUser ? Alignment.centerLeft : Alignment.centerRight,
      child: Container(
        constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * .88),
        margin: const EdgeInsets.symmetric(vertical: 6),
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: isUser ? const Color(0xFF16202E) : kNxPanel,
          borderRadius: BorderRadius.circular(18),
          border: Border.all(color: isUser ? kNxLine : kNxGold.withValues(alpha: .22)),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(isUser ? Icons.person_outline : Icons.auto_awesome,
                    size: 14, color: isUser ? kNxMuted : kNxGold),
                const SizedBox(width: 6),
                Text(isUser ? 'أنت' : 'NEXORA',
                    style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.bold,
                        color: isUser ? kNxMuted : kNxGold)),
                const Spacer(),
                if (!isUser)
                  IconButton(
                    visualDensity: VisualDensity.compact,
                    padding: EdgeInsets.zero,
                    constraints: const BoxConstraints(),
                    icon: const Icon(Icons.volume_up_outlined, size: 16, color: kNxMuted),
                    onPressed: () => _speak(text),
                  ),
                if (!isUser)
                  IconButton(
                    visualDensity: VisualDensity.compact,
                    padding: EdgeInsets.zero,
                    constraints: const BoxConstraints(),
                    icon: const Icon(Icons.copy_rounded, size: 16, color: kNxMuted),
                    onPressed: () async {
                      await Clipboard.setData(ClipboardData(text: text));
                      if (!mounted) return;
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text('اتنسخ'), duration: Duration(seconds: 1)),
                      );
                    },
                  ),
              ],
            ),
            const SizedBox(height: 8),
            SelectableText(text, style: const TextStyle(fontSize: 14.5, height: 1.6, color: kNxText)),
            if (_imageIn(text) != null) ...[
              const SizedBox(height: 10),
              ClipRRect(
                borderRadius: BorderRadius.circular(14),
                child: Image.network(
                  '$server/api/images/${_imageIn(text)}',
                  width: double.infinity,
                  fit: BoxFit.cover,
                  loadingBuilder: (context, child, progress) => progress == null
                      ? child
                      : const Padding(
                          padding: EdgeInsets.all(20),
                          child: Center(child: CircularProgressIndicator(color: kNxGold, strokeWidth: 2)),
                        ),
                  errorBuilder: (context, error, stack) => const Text(
                    'الصورة اتحفظت على الخادم بس مش قادر أعرضها دلوقتي.',
                    style: TextStyle(fontSize: 11, color: kNxMuted),
                  ),
                ),
              ),
            ],
            if (sources.isNotEmpty) ...[
              const SizedBox(height: 10),
              const Divider(color: kNxLine, height: 1),
              const SizedBox(height: 8),
              const Text('المصادر',
                  style: TextStyle(fontSize: 11, color: kNxMuted, fontWeight: FontWeight.bold)),
              ...sources.map((s) {
                final url = (s['url'] ?? '').toString();
                return InkWell(
                  onTap: () => _openUrl(url),
                  child: Padding(
                    padding: const EdgeInsets.symmetric(vertical: 4),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.link_rounded, size: 14, color: kNxGold),
                        const SizedBox(width: 6),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text((s['title'] ?? url).toString(),
                                  style: const TextStyle(
                                      fontSize: 12,
                                      color: kNxText,
                                      decoration: TextDecoration.underline)),
                              Text(url,
                                  textDirection: TextDirection.ltr,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: const TextStyle(fontSize: 10, color: kNxMuted)),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              }),
            ],
            if (steps.isNotEmpty && !failed) ...[
              const SizedBox(height: 8),
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: steps
                    .take(4)
                    .map((s) => Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                          decoration: BoxDecoration(
                            color: kNxBg,
                            borderRadius: BorderRadius.circular(999),
                            border: Border.all(color: kNxLine),
                          ),
                          child: Text(s, style: const TextStyle(fontSize: 10, color: kNxMuted)),
                        ))
                    .toList(),
              ),
            ],
            if (failed) ...[
              const SizedBox(height: 10),
              Row(
                children: [
                  OutlinedButton.icon(
                    onPressed: () => _retry(conversation),
                    icon: const Icon(Icons.refresh_rounded, size: 16),
                    label: const Text('جرب تاني'),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }

  String? _imageIn(String text) {
    final match = RegExp(r'img-[a-f0-9]{6,}\.jpg').firstMatch(text);
    return match?.group(0);
  }

  void _retry(Conversation conversation) {
    final messages = conversation.messages;
    if (messages.isEmpty) return;
    // drop the failed reply and re-ask the last user message
    if ((messages.last['failed'] ?? false) == true) messages.removeLast();
    final lastUser = messages.lastWhere((m) => (m['role'] ?? '') == 'user', orElse: () => {});
    final text = (lastUser['text'] ?? '').toString();
    if (text.isEmpty) return;
    if (messages.isNotEmpty && (messages.last['role'] ?? '') == 'user') messages.removeLast();
    _send(retryText: text);
  }

  Future<void> _openUrl(String url) async {
    final uri = Uri.tryParse(url);
    if (uri == null) return;
    final ok = await launchUrl(uri, mode: LaunchMode.externalApplication);
    if (!ok && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('مش قادر أفتح: $url')));
    }
  }

  Widget _composer() => SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(12, 6, 12, 12),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (attachmentName != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Row(
                    children: [
                      const Icon(Icons.attach_file, size: 14, color: kNxGold),
                      const SizedBox(width: 6),
                      Expanded(
                        child: Text(
                          attachmentName!,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(fontSize: 11, color: kNxMuted),
                        ),
                      ),
                      IconButton(
                        visualDensity: VisualDensity.compact,
                        icon: const Icon(Icons.close, size: 14, color: kNxMuted),
                        onPressed: () => setState(() {
                          attachmentName = null;
                          attachmentText = null;
                        }),
                      ),
                    ],
                  ),
                ),
              Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Expanded(
                child: TextField(
                  controller: controller,
                  minLines: 1,
                  maxLines: 5,
                  textInputAction: TextInputAction.send,
                  onSubmitted: (_) => _send(),
                  style: const TextStyle(fontSize: 14.5),
                  decoration: const InputDecoration(
                    hintText: 'اكتب رسالتك…',
                    contentPadding: EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                  ),
                ),
              ),
              IconButton(
                tooltip: 'إرفاق ملف',
                onPressed: uploading ? null : _pickFile,
                icon: uploading
                    ? const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2, color: kNxGold),
                      )
                    : const Icon(Icons.attach_file_rounded, color: kNxMuted, size: 20),
              ),
              IconButton(
                tooltip: listening ? 'إيقاف التسجيل' : 'تسجيل صوتي',
                onPressed: _toggleListen,
                icon: Icon(
                  listening ? Icons.mic : Icons.mic_none_rounded,
                  color: listening ? kNxGold : kNxMuted,
                  size: 22,
                ),
              ),
              const SizedBox(width: 4),
              GestureDetector(
                onTap: sending ? null : () => _send(),
                child: Container(
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    gradient: const LinearGradient(colors: [kNxGold2, kNxGold]),
                    borderRadius: BorderRadius.circular(16),
                    boxShadow: [BoxShadow(color: kNxGold.withValues(alpha: .25), blurRadius: 18)],
                  ),
                  child: sending
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(strokeWidth: 2, color: Color(0xFF1A1408)),
                        )
                      : const Icon(Icons.send_rounded, color: Color(0xFF1A1408), size: 20),
                ),
              ),
            ],
              ),
            ],
          ),
        ),
      );

  Widget _drawer() => Drawer(
        backgroundColor: kNxBg,
        child: SafeArea(
          child: Column(
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
                child: Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        gradient: const LinearGradient(colors: [kNxGold2, kNxGold]),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: const Icon(Icons.auto_awesome, color: Color(0xFF1A1408), size: 18),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text('NEXORA AI',
                              style: TextStyle(fontWeight: FontWeight.w800, letterSpacing: 1)),
                          Text('${session.name} · v$kNxVersion', style: const TextStyle(fontSize: 11, color: kNxMuted)),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 14),
                child: SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    style: FilledButton.styleFrom(
                      backgroundColor: kNxGold,
                      foregroundColor: const Color(0xFF1A1408),
                      padding: const EdgeInsets.symmetric(vertical: 12),
                    ),
                    onPressed: _newChat,
                    icon: const Icon(Icons.add, size: 18),
                    label: const Text('محادثة جديدة'),
                  ),
                ),
              ),
              const SizedBox(height: 10),
              const Padding(
                padding: EdgeInsets.symmetric(horizontal: 18),
                child: Align(
                  alignment: Alignment.centerRight,
                  child: Text('المحادثات', style: TextStyle(fontSize: 11, color: kNxMuted)),
                ),
              ),
              Expanded(
                child: ListView.builder(
                  padding: const EdgeInsets.symmetric(vertical: 6),
                  itemCount: store.conversations.length,
                  itemBuilder: (context, i) {
                    final conversation = store.conversations[i];
                    final active = conversation.id == current?.id;
                    return ListTile(
                      dense: true,
                      selected: active,
                      selectedTileColor: kNxPanel,
                      leading: const Icon(Icons.chat_bubble_outline, size: 16, color: kNxMuted),
                      title: Text(conversation.title,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(fontSize: 13, color: active ? kNxGold2 : kNxText)),
                      trailing: IconButton(
                        icon: const Icon(Icons.delete_outline, size: 16, color: kNxMuted),
                        onPressed: () => _delete(conversation),
                      ),
                      onTap: () => _open(conversation),
                    );
                  },
                ),
              ),
              const Divider(color: kNxLine, height: 1),
              ListTile(
                dense: true,
                leading: const Icon(Icons.workspace_premium_outlined, color: kNxGold, size: 18),
                title: const Text('الخطط والاشتراك', style: TextStyle(fontSize: 13)),
                onTap: () {
                  Navigator.of(context).maybePop();
                  _openPlans();
                },
              ),
              ListTile(
                dense: true,
                leading: const Icon(Icons.settings_outlined, size: 18, color: kNxMuted),
                title: const Text('الإعدادات', style: TextStyle(fontSize: 13)),
                onTap: () {
                  Navigator.of(context).maybePop();
                  _openSettings();
                },
              ),
              ListTile(
                dense: true,
                leading: const Icon(Icons.shield_outlined, size: 18, color: kNxMuted),
                title: const Text('لوحة الإدارة', style: TextStyle(fontSize: 13)),
                onTap: () {
                  Navigator.of(context).maybePop();
                  _openAdmin();
                },
              ),
              const SizedBox(height: 8),
            ],
          ),
        ),
      );
}

class _TypingBubble extends StatefulWidget {
  const _TypingBubble();

  @override
  State<_TypingBubble> createState() => _TypingBubbleState();
}

class _TypingBubbleState extends State<_TypingBubble> with SingleTickerProviderStateMixin {
  late final AnimationController _controller =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 900))..repeat(reverse: true);

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Align(
        alignment: Alignment.centerRight,
        child: Container(
          margin: const EdgeInsets.symmetric(vertical: 6),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          decoration: BoxDecoration(
            color: kNxPanel,
            borderRadius: BorderRadius.circular(18),
            border: Border.all(color: kNxGold.withValues(alpha: .2)),
          ),
          child: FadeTransition(
            opacity: Tween<double>(begin: .35, end: 1).animate(_controller),
            child: const Text('NEXORA بيكتب…', style: TextStyle(fontSize: 12, color: kNxMuted)),
          ),
        ),
      );
}
