import 'dart:convert';

import 'package:http/http.dart' as http;

class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}

class ApiClient {
  ApiClient({required this.baseUrl, http.Client? client})
      : _client = client ?? http.Client();

  final String baseUrl;
  final http.Client _client;
  String? _bearerToken;

  void setBearerToken(String? token) => _bearerToken = token;

  Uri resolveUri(String path) {
    final configuredUri = baseUrl.startsWith('/')
        ? Uri.base.resolve(baseUrl)
        : Uri.parse(baseUrl);
    return configuredUri.resolve(path);
  }

  Future<Object?> get(String path) => _send('GET', path);

  Future<Object?> post(String path, Map<String, Object?> body) =>
      _send('POST', path, body: body);

  Future<Object?> patch(String path, Map<String, Object?> body) =>
      _send('PATCH', path, body: body);

  Future<Object?> delete(String path) => _send('DELETE', path);

  Future<Object?> _send(
    String method,
    String path, {
    Map<String, Object?>? body,
  }) async {
    final uri = Uri.parse('$baseUrl$path');
    final headers = <String, String>{'Accept': 'application/json'};
    if (body != null) headers['Content-Type'] = 'application/json';
    if (_bearerToken != null) {
      headers['Authorization'] = 'Bearer $_bearerToken';
    }

    try {
      final request = http.Request(method, uri)..headers.addAll(headers);
      if (body != null) request.body = jsonEncode(body);
      final streamed =
          await _client.send(request).timeout(const Duration(seconds: 10));
      final response = await http.Response.fromStream(streamed);
      final decoded = response.body.isEmpty ? null : jsonDecode(response.body);
      if (response.statusCode < 200 || response.statusCode >= 300) {
        throw ApiException(
          _errorMessage(response.statusCode, decoded),
          statusCode: response.statusCode,
        );
      }
      return decoded;
    } on ApiException {
      rethrow;
    } catch (error) {
      throw ApiException('API no disponible: $error');
    }
  }

  String _errorMessage(int statusCode, Object? decoded) {
    final prefix = switch (statusCode) {
      401 => 'Tu sesión no es válida. Inicia sesión nuevamente.',
      403 => 'No tienes acceso a este recurso.',
      409 => 'La solicitud entra en conflicto con los datos existentes.',
      422 => 'Revisa los datos enviados.',
      _ => null,
    };
    if (decoded case {'detail': final String detail}) {
      return prefix == null ? detail : '$prefix\n$detail';
    }
    if (decoded case {'detail': final List<Object?> details}) {
      final messages = details.map((item) {
        if (item
            case {
              'msg': final Object message,
              'loc': final List<Object?> location
            }) {
          final field = location.isEmpty ? 'payload' : location.last;
          return '$field: $message';
        }
        return item.toString();
      }).join('\n');
      return '${prefix ?? 'Revisa los datos enviados.'}\n$messages';
    }
    return prefix ?? 'La solicitud no pudo completarse';
  }
}
