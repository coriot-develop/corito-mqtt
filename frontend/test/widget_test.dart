import 'package:coriot_app/app.dart';
import 'package:coriot_app/core/http/api_client.dart';
import 'package:coriot_app/services/auth_service.dart';
import 'package:coriot_app/services/iot_service.dart';
import 'package:coriot_app/state/app_state.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';

void main() {
  testWidgets('muestra la pantalla de inicio de sesión', (tester) async {
    final api = ApiClient(baseUrl: 'http://127.0.0.1:1/api/v1');
    await tester.pumpWidget(
      ChangeNotifierProvider(
        create: (_) => AppState(
          authService: AuthService(api),
          iotService: IotService(api),
        ),
        child: const CoriotApp(),
      ),
    );
    expect(find.text('Iniciar sesión'), findsOneWidget);
  });
}
