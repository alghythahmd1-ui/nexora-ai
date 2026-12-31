import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nexora_ai/src/nexora_api.dart';

NexoraApi apiWith(MockClientHandler handler) => NexoraApi(
      baseUrl: 'https://example.test',
      client: MockClient(handler),
    );

/// http.Response encodes a String body as latin1, which cannot hold Arabic.
/// Build the payload as UTF-8 bytes instead, exactly like the real server.
http.Response jsonResponse(Object body, [int status = 200]) => http.Response.bytes(
      utf8.encode(jsonEncode(body)),
      status,
      headers: const {'content-type': 'application/json; charset=utf-8'},
    );

void main() {
  test('normalizeBaseUrl adds a scheme and drops slashes', () {
    expect(NexoraApi.normalizeBaseUrl('  example.com/  '), 'https://example.com');
    expect(NexoraApi.normalizeBaseUrl('http://10.0.2.2:8000//'),
        'http://10.0.2.2:8000');
    expect(NexoraApi.normalizeBaseUrl(''), '');
  });

  test('health parses the payload', () async {
    final api = apiWith((request) async {
      expect(request.url.path, '/health');
      return jsonResponse({'ok': true, 'app': 'NEXORA AI', 'mode': 'demo'});
    });
    final info = await api.health();
    expect(info.ok, isTrue);
    expect(info.mode, 'demo');
  });

  test('runAgent sends the contract the backend expects', () async {
    late Map<String, dynamic> sent;
    final api = apiWith((request) async {
      sent = jsonDecode(request.body) as Map<String, dynamic>;
      return jsonResponse({
        'reply': 'الناتج: 100',
        'steps': ['خطوة أولى', 42],
        'mode': 'demo',
      });
    });

    final reply = await api.runAgent(
      message: '12*8+4',
      history: [
        {'role': 'user', 'content': 'مرحبا'},
      ],
    );

    expect(sent['message'], '12*8+4');
    expect((sent['history'] as List).length, 1);
    expect(reply.reply, 'الناتج: 100');
    expect(reply.steps, ['خطوة أولى', '42']);
    expect(reply.mode, 'demo');
  });

  test('non-2xx becomes NexoraHttpException', () async {
    final api = apiWith((_) async => jsonResponse({'error': 'rate_limited'}, 429));
    expect(
      () => api.runAgent(message: 'x'),
      throwsA(isA<NexoraHttpException>()
          .having((e) => e.statusCode, 'statusCode', 429)
          .having((e) => e.errorCode, 'errorCode', 'rate_limited')),
    );
  });

  test('bad body becomes NexoraFormatException', () async {
    final api = apiWith(
      (_) async => http.Response.bytes(utf8.encode('<html>oops</html>'), 200),
    );
    expect(
      () => api.runAgent(message: 'x'),
      throwsA(isA<NexoraFormatException>()),
    );
  });

  test('empty reply becomes NexoraFormatException', () async {
    final api = apiWith((_) async => jsonResponse({'reply': '   '}));
    expect(
      () => api.runAgent(message: 'x'),
      throwsA(isA<NexoraFormatException>()),
    );
  });

  test('a blank base url fails before any request', () async {
    final api = NexoraApi(baseUrl: '', client: MockClient((_) async {
      fail('no request should be made');
    }));
    expect(
      () => api.runAgent(message: 'x'),
      throwsA(isA<NexoraNetworkException>()),
    );
  });
}
