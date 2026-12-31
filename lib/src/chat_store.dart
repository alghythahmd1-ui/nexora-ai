import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import 'nexora_api.dart';

/// What a screen needs to know about the signed-in user.
abstract class SessionLike {
  bool get isPro;
  String get userId;
  String get name;
  String? get token;
  int get usedToday;
  int get dailyLimit;
  Future<void> refresh(NexoraApi api);
}

/// Local account state: device id, session token and the server's user view.
class Session implements SessionLike {
  Session({this.deviceId = '', this.token = '', this.user = const {}});

  static const _prefsDevice = 'nexora_device_id';
  static const _prefsToken = 'nexora_token';

  String deviceId;

  @override
  String token;
  Map<String, dynamic> user;

  @override
  String get userId => deviceId;

  bool get signedIn => deviceId.isNotEmpty;
  bool get hasPassword => user['has_password'] == true;

  @override
  bool get isPro => (user['plan'] ?? 'free').toString() == 'pro';

  @override
  int get usedToday => (user['used_today'] as num?)?.toInt() ?? 0;

  @override
  int get dailyLimit => (user['daily_limit'] as num?)?.toInt() ?? 0;
  int get remaining => isPro ? -1 : (dailyLimit - usedToday).clamp(0, 9999);
  @override
  String get name => (user['name'] ?? 'مستخدم').toString();
  int get proPrice => (user['pro_price'] as num?)?.toInt() ?? 100;
  String get currency => (user['currency'] ?? 'EGP').toString();

  static Future<Session> load() async {
    final session = Session();
    try {
      final prefs = await SharedPreferences.getInstance();
      session.deviceId = prefs.getString(_prefsDevice) ?? '';
      session.token = prefs.getString(_prefsToken) ?? '';
    } catch (_) {
      // preferences are a convenience only
    }
    return session;
  }

  Future<void> save() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_prefsDevice, deviceId);
      await prefs.setString(_prefsToken, token);
    } catch (_) {
      // ignore
    }
  }

  Future<void> clear() async {
    deviceId = '';
    token = '';
    user = const {};
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.remove(_prefsDevice);
      await prefs.remove(_prefsToken);
    } catch (_) {
      // ignore
    }
  }

  /// Registers this device once, so the server can track the plan and quota.
  Future<void> ensure(NexoraApi api) async {
    if (deviceId.isEmpty) {
      final data = await api.register(name: 'مستخدم NEXORA');
      user = Map<String, dynamic>.from(data['user'] as Map? ?? {});
      deviceId = (user['id'] ?? '').toString();
      token = (data['token'] ?? '').toString();
      await save();
      return;
    }
    await refresh(api);
  }

  @override
  @override
  Future<void> refresh(NexoraApi api) async {
    if (deviceId.isEmpty) return;
    try {
      final data = await api.me(deviceId);
      user = Map<String, dynamic>.from(data['user'] as Map? ?? {});
    } catch (_) {
      // keep the last known plan when offline
    }
  }

  Future<void> login(NexoraApi api, String password) async {
    final data = await api.login(deviceId: deviceId, password: password);
    user = Map<String, dynamic>.from(data['user'] as Map? ?? {});
    token = (data['token'] ?? '').toString();
    await save();
  }

  Future<void> setPassword(NexoraApi api, String password) async {
    final data = await api.register(deviceId: deviceId, name: name, password: password);
    user = Map<String, dynamic>.from(data['user'] as Map? ?? {});
    token = (data['token'] ?? '').toString();
    await save();
  }
}

/// One saved conversation.
class Conversation {
  Conversation({required this.id, required this.title, required this.messages, this.updatedAt = 0});

  String id;
  String title;
  List<Map<String, dynamic>> messages;
  int updatedAt;

  Map<String, dynamic> toJson() => {
        'id': id,
        'title': title,
        'messages': messages,
        'updatedAt': updatedAt,
      };

  static Conversation fromJson(Map<String, dynamic> json) => Conversation(
        id: (json['id'] ?? '').toString(),
        title: (json['title'] ?? 'محادثة').toString(),
        messages: ((json['messages'] as List?) ?? [])
            .whereType<Map>()
            .map((m) => Map<String, dynamic>.from(m))
            .toList(),
        updatedAt: (json['updatedAt'] as num?)?.toInt() ?? 0,
      );
}

/// Conversations persisted on the device (no server round trip needed).
class ChatStore {
  static const _key = 'nexora_conversations';

  List<Conversation> conversations = [];

  static Future<ChatStore> load() async {
    final store = ChatStore();
    try {
      final prefs = await SharedPreferences.getInstance();
      final raw = prefs.getString(_key);
      if (raw != null && raw.isNotEmpty) {
        final list = jsonDecode(raw);
        if (list is List) {
          store.conversations = list
              .whereType<Map>()
              .map((m) => Conversation.fromJson(Map<String, dynamic>.from(m)))
              .toList();
        }
      }
    } catch (_) {
      // a corrupt store should never block the app
    }
    store.conversations.sort((a, b) => b.updatedAt.compareTo(a.updatedAt));
    return store;
  }

  Future<void> persist() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final raw = jsonEncode(conversations.map((c) => c.toJson()).toList());
      await prefs.setString(_key, raw);
    } catch (_) {
      // ignore
    }
  }

  Conversation create() {
    final now = DateTime.now().millisecondsSinceEpoch;
    final conversation = Conversation(id: 'c$now', title: 'محادثة جديدة', messages: [], updatedAt: now);
    conversations.insert(0, conversation);
    return conversation;
  }

  void touch(Conversation conversation) {
    conversation.updatedAt = DateTime.now().millisecondsSinceEpoch;
    conversations.sort((a, b) => b.updatedAt.compareTo(a.updatedAt));
  }

  void remove(String id) {
    conversations.removeWhere((c) => c.id == id);
  }
}
