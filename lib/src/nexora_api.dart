import 'dart:async';
import 'dart:convert';
import 'dart:io' show SocketException;

import 'package:http/http.dart' as http;

/// Thrown when the backend cannot be reached at all (no network, DNS, refused).
class NexoraNetworkException implements Exception {
  NexoraNetworkException(this.detail);
  final String detail;
  @override
  String toString() => 'NexoraNetworkException: $detail';
}

/// Thrown when the request took longer than the allowed time.
class NexoraTimeoutException implements Exception {
  NexoraTimeoutException(this.seconds);
  final int seconds;
  @override
  String toString() => 'NexoraTimeoutException: $seconds s';
}

/// Thrown when the backend answered with a non-2xx status.
class NexoraHttpException implements Exception {
  NexoraHttpException(this.statusCode, this.errorCode, this.body);
  final int statusCode;
  final String errorCode;
  final String body;
  @override
  String toString() => 'NexoraHttpException($statusCode, $errorCode)';
}

/// Thrown when the backend answered 2xx but the body was not usable.
class NexoraFormatException implements Exception {
  NexoraFormatException(this.detail);
  final String detail;
  @override
  String toString() => 'NexoraFormatException: $detail';
}

class SourceLink {
  SourceLink({required this.title, required this.url, this.engine});

  final String title;
  final String url;
  final String? engine;
}

class AgentReply {
  AgentReply({
    required this.reply,
    required this.steps,
    this.mode,
    this.sources = const [],
    this.model,
  });

  final String reply;
  final List<String> steps;
  final String? mode;
  final String? model;
  final List<SourceLink> sources;
}

class HealthInfo {
  HealthInfo({required this.ok, required this.app, required this.mode});

  final bool ok;
  final String app;
  final String mode;
}

/// Thin client for the NEXORA AI backend.
///
/// Deliberately free of Flutter imports so it can be unit tested and smoke
/// tested with plain Dart.
class NexoraApi {
  NexoraApi({
    required String baseUrl,
    http.Client? client,
    this.timeout = const Duration(seconds: 55),
  })  : baseUrl = normalizeBaseUrl(baseUrl),
        _client = client ?? http.Client();

  final String baseUrl;
  final Duration timeout;
  final http.Client _client;

  /// Adds a scheme when missing and drops trailing slashes.
  static String normalizeBaseUrl(String raw) {
    var value = raw.trim();
    if (value.isEmpty) return value;
    if (!value.startsWith('http://') && !value.startsWith('https://')) {
      value = 'https://$value';
    }
    while (value.endsWith('/')) {
      value = value.substring(0, value.length - 1);
    }
    return value;
  }

  Uri _uri(String path) {
    if (baseUrl.isEmpty) {
      throw NexoraNetworkException('عنوان الخادم فاضي');
    }
    return Uri.parse('$baseUrl$path');
  }

  Future<HealthInfo> health() async {
    final data = await _request(() => _client.get(_uri('/health')));
    return HealthInfo(
      ok: data['ok'] == true,
      app: (data['app'] ?? '').toString(),
      mode: (data['mode'] ?? 'unknown').toString(),
    );
  }

  Future<AgentReply> runAgent({
    required String message,
    List<Map<String, String>> history = const [],
    String? attachmentText,
    String? token,
  }) async {
    final payload = jsonEncode({
      'message': message,
      'history': history,
      if (attachmentText != null && attachmentText.isNotEmpty) 'attachment_text': attachmentText,
    });
    final data = await _request(
      () => _client.post(
        _uri('/api/agent/run'),
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
        },
        body: payload,
      ),
    );

    final text = (data['reply'] ?? '').toString().trim();
    if (text.isEmpty) {
      throw NexoraFormatException('الخادم رد من غير نص');
    }
    final rawSteps = data['steps'];
    final steps = <String>[];
    if (rawSteps is List) {
      for (final step in rawSteps) {
        final value = step?.toString().trim() ?? '';
        if (value.isNotEmpty) steps.add(value);
      }
    }
    final sources = <SourceLink>[];
    final rawSources = data['sources'];
    if (rawSources is List) {
      for (final item in rawSources) {
        if (item is Map) {
          final url = (item['url'] ?? '').toString().trim();
          if (url.isEmpty) continue;
          sources.add(SourceLink(
            title: (item['title'] ?? url).toString().trim(),
            url: url,
            engine: item['engine']?.toString(),
          ));
        }
      }
    }

    return AgentReply(
      reply: text,
      steps: steps,
      mode: data['mode']?.toString(),
      model: data['model']?.toString(),
      sources: sources,
    );
  }

  /// Streams the answer as it arrives (server-sent events).
  Future<AgentReply> runAgentStream({
    required String message,
    List<Map<String, String>> history = const [],
    String? attachmentText,
    String? token,
    required void Function(String delta) onDelta,
  }) async {
    final request = http.Request('POST', _uri('/api/agent/stream'))
      ..headers.addAll({
        'Content-Type': 'application/json; charset=utf-8',
        'Accept': 'text/event-stream',
        if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
      })
      ..body = jsonEncode({
        'message': message,
        'history': history,
        if (attachmentText != null && attachmentText.isNotEmpty) 'attachment_text': attachmentText,
      });

    final response = await _client.send(request).timeout(const Duration(seconds: 90));
    if (response.statusCode != 200) {
      throw NexoraHttpException(response.statusCode, 'stream_failed', '');
    }

    final buffer = StringBuffer();
    final sources = <SourceLink>[];
    final steps = <String>[];
    String mode = 'ai';
    String? model;

    await for (final line in response.stream.transform(utf8.decoder).transform(const LineSplitter())) {
      if (!line.startsWith('data: ')) continue;
      final payload = line.substring(6).trim();
      if (payload.isEmpty) continue;
      Map<String, dynamic> event;
      try {
        event = jsonDecode(payload) as Map<String, dynamic>;
      } catch (_) {
        continue;
      }
      if (event['meta'] is Map) {
        final meta = event['meta'] as Map;
        mode = (meta['mode'] ?? mode).toString();
        model = meta['model']?.toString();
      }
      final delta = event['delta'];
      if (delta is String && delta.isNotEmpty) {
        buffer.write(delta);
        onDelta(delta);
      }
      if (event['done'] == true) {
        final rawSources = event['sources'];
        if (rawSources is List) {
          for (final item in rawSources) {
            if (item is Map && (item['url'] ?? '').toString().isNotEmpty) {
              sources.add(SourceLink(
                title: (item['title'] ?? item['url']).toString(),
                url: item['url'].toString(),
              ));
            }
          }
        }
        final rawSteps = event['steps'];
        if (rawSteps is List) {
          steps.addAll(rawSteps.map((s) => s.toString()));
        }
      }
      if (event['error'] != null) {
        throw NexoraFormatException(event['error'].toString());
      }
    }

    final text = buffer.toString().trim();
    if (text.isEmpty) throw NexoraFormatException('empty_reply');
    return AgentReply(reply: text, steps: steps, mode: mode, model: model, sources: sources);
  }

  Map<String, String> _authHeaders(String? token) => {
        'Content-Type': 'application/json; charset=utf-8',
        if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
      };

  Future<Map<String, dynamic>> register({
    String? deviceId,
    String? name,
    String? password,
  }) {
    return _request(
      () => _client.post(
        _uri('/api/auth/register'),
        headers: _authHeaders(null),
        body: jsonEncode({
          if (deviceId != null) 'device_id': deviceId,
          if (name != null) 'name': name,
          if (password != null) 'password': password,
        }),
      ),
    );
  }

  Future<Map<String, dynamic>> login({
    required String deviceId,
    required String password,
  }) {
    return _request(
      () => _client.post(
        _uri('/api/auth/login'),
        headers: _authHeaders(null),
        body: jsonEncode({'device_id': deviceId, 'password': password}),
      ),
    );
  }

  Future<Map<String, dynamic>> me(String userId) {
    return _request(() => _client.get(_uri('/api/me?user_id=$userId')));
  }

  Future<Map<String, dynamic>> plans() {
    return _request(() => _client.get(_uri('/api/plans')));
  }

  Future<Map<String, dynamic>> requestPayment({
    required String userId,
    required String method,
    String note = '',
    String image = '',
    String? token,
  }) {
    return _request(
      () => _client.post(
        _uri('/api/payment/request'),
        headers: _authHeaders(token),
        body: jsonEncode({
          'user_id': userId,
          'method': method,
          'note': note,
          'image': image,
        }),
      ),
    );
  }

  Future<Map<String, dynamic>> uploadFile({
    required String name,
    required String mime,
    required List<int> bytes,
  }) {
    return _request(
      () => _client.post(
        _uri('/api/files/upload'),
        headers: const {'Content-Type': 'application/json; charset=utf-8'},
        body: jsonEncode({
          'name': name,
          'mime': mime,
          'data': base64Encode(bytes),
        }),
      ),
      timeout: const Duration(seconds: 90),
    );
  }

  Future<Map<String, dynamic>> memory(String userId) {
    return _request(() => _client.get(_uri('/api/memory?user_id=$userId')));
  }

  Future<Map<String, dynamic>> clearMemory({required String userId, required String token}) {
    return _request(
      () => _client.post(
        _uri('/api/memory/clear'),
        headers: _authHeaders(token),
        body: jsonEncode({'user_id': userId}),
      ),
    );
  }

  Future<Map<String, dynamic>> deleteAccount({
    required String userId,
    required String token,
  }) {
    return _request(
      () => _client.post(
        _uri('/api/account/delete'),
        headers: _authHeaders(token),
        body: jsonEncode({'user_id': userId}),
      ),
    );
  }

  Map<String, String> _adminHeaders(String adminKey) => {
        'X-Nexora-Admin-Key': adminKey,
        'Accept': 'application/json',
      };

  Future<List<Map<String, dynamic>>> pendingApprovals(String adminKey) async {
    final data = await _request(
      () => _client.get(_uri('/api/admin/pending'), headers: _adminHeaders(adminKey)),
    );
    final raw = data['pending'];
    final out = <Map<String, dynamic>>[];
    if (raw is List) {
      for (final item in raw) {
        if (item is Map) out.add(Map<String, dynamic>.from(item));
      }
    }
    return out;
  }

  Future<Map<String, dynamic>> decideApproval({
    required String adminKey,
    required String actionId,
    required bool approve,
  }) {
    final path = approve ? '/api/admin/approve/' : '/api/admin/reject/';
    return _request(
      () => _client.post(_uri('$path$actionId'), headers: _adminHeaders(adminKey)),
    );
  }

  Future<List<Map<String, dynamic>>> adminErrors(String adminKey) async {
    final data = await _request(
      () => _client.get(_uri('/api/admin/errors'), headers: _adminHeaders(adminKey)),
    );
    final raw = data['errors'];
    final out = <Map<String, dynamic>>[];
    if (raw is List) {
      for (final item in raw) {
        if (item is Map) out.add(Map<String, dynamic>.from(item));
      }
    }
    return out;
  }

  Future<Map<String, dynamic>> adminOverview(String adminKey) => _request(
        () => _client.get(_uri('/api/admin/overview'), headers: _adminHeaders(adminKey)),
      );

  Future<Map<String, dynamic>> _request(
    Future<http.Response> Function() send, {
    Duration? timeout,
  }) async {
    http.Response response;
    try {
      response = await send().timeout(timeout ?? this.timeout);
    } on TimeoutException {
      throw NexoraTimeoutException((timeout ?? this.timeout).inSeconds);
    } on SocketException catch (error) {
      throw NexoraNetworkException(error.message);
    } on http.ClientException catch (error) {
      throw NexoraNetworkException(error.message);
    }

    final body = utf8.decode(response.bodyBytes, allowMalformed: true);
    Map<String, dynamic>? decoded;
    if (body.isNotEmpty) {
      try {
        final parsed = jsonDecode(body);
        if (parsed is Map<String, dynamic>) decoded = parsed;
      } catch (_) {
        decoded = null;
      }
    }

    if (response.statusCode < 200 || response.statusCode >= 300) {
      final code = (decoded?['error'] ?? '').toString();
      throw NexoraHttpException(response.statusCode, code, body);
    }
    if (decoded == null) {
      throw NexoraFormatException('رد الخادم مش JSON صالح');
    }
    return decoded;
  }

  void close() => _client.close();
}
