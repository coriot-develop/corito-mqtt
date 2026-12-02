import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'app.dart';
import 'core/config/api_config.dart';
import 'core/http/api_client.dart';
import 'core/http/http_client_factory.dart';
import 'services/auth_service.dart';
import 'services/iot_service.dart';
import 'state/app_state.dart';

void main() {
  final apiClient = ApiClient(
    baseUrl: ApiConfig.baseUrl,
    client: createHttpClient(),
  );

  runApp(
    ChangeNotifierProvider(
      create: (_) => AppState(
        authService: AuthService(apiClient),
        iotService: IotService(apiClient),
      ),
      child: const CoriotApp(),
    ),
  );
}
