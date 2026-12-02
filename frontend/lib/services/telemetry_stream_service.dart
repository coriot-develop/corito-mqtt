import 'dart:convert';

import 'package:web_socket_channel/web_socket_channel.dart';

import '../core/config/api_config.dart';

class TelemetryStreamService {
  WebSocketChannel? _channel;

  Future<Stream<Map<String, Object?>>> connect() async {
    await close();
    final channel = WebSocketChannel.connect(_streamUri());
    _channel = channel;
    await channel.ready;
    return channel.stream.map((message) {
      final decoded = jsonDecode(message as String);
      return Map<String, Object?>.from(decoded as Map);
    });
  }

  Future<void> close() async {
    final channel = _channel;
    _channel = null;
    await channel?.sink.close();
  }

  Uri _streamUri() {
    final configured = ApiConfig.baseUrl;
    final httpUri = configured.startsWith('/')
        ? Uri.base.resolve(configured)
        : Uri.parse(configured);
    final path = httpUri.path.endsWith('/')
        ? '${httpUri.path}telemetria/stream'
        : '${httpUri.path}/telemetria/stream';
    return httpUri.replace(
      scheme: httpUri.scheme == 'https' ? 'wss' : 'ws',
      path: path,
      query: null,
      fragment: null,
    );
  }
}
