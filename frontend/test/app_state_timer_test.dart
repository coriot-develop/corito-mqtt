import 'package:coriot_app/core/http/api_client.dart';
import 'package:coriot_app/models/device_timer.dart';
import 'package:coriot_app/models/user.dart';
import 'package:coriot_app/services/auth_service.dart';
import 'package:coriot_app/services/iot_service.dart';
import 'package:coriot_app/state/app_state.dart';
import 'package:flutter_test/flutter_test.dart';

const _pendingTimer = DeviceTimer(
  idTemporizador: 'timer-1',
  idDispositivo: 'device-1',
  nombre: 'Riego',
  horaInicio: '06:00:00',
  duracionSegundos: 60,
  diasSemana: [1],
  activo: true,
  estadoSincronizacion: 'PENDING',
);

final _syncedTimer = DeviceTimer(
  idTemporizador: 'timer-1',
  idDispositivo: 'device-1',
  nombre: 'Riego',
  horaInicio: '06:00:00',
  duracionSegundos: 60,
  diasSemana: const [1],
  activo: true,
  estadoSincronizacion: 'SYNCED',
  fechaSincronizacion: DateTime.utc(2026, 8, 11),
);

class _FakeIotService extends IotService {
  _FakeIotService() : super(ApiClient(baseUrl: 'http://unused'));

  @override
  Future<DeviceTimer> createTimer(
    String idDispositivo,
    Map<String, Object?> data,
  ) async =>
      _pendingTimer;

  @override
  Future<List<DeviceTimer>> timers(String idDispositivo) async =>
      [_syncedTimer];
}

void main() {
  test('interpreta la repetición periódica opcional', () {
    final timer = DeviceTimer.fromJson({
      'idTemporizador': 'timer-2',
      'idDispositivo': 'device-1',
      'nombre': 'Riego repetido',
      'horaInicio': '06:00:00',
      'duracionSegundos': 120,
      'intervalSeconds': 7200,
      'diasSemana': [1, 2, 3, 4, 5, 6, 7],
      'activo': true,
      'estadoSincronizacion': 'PENDING',
      'fechaSincronizacion': null,
    });

    expect(timer.intervalSeconds, 7200);
  });

  testWidgets('reconcilia PENDING con el estado REST confirmado',
      (tester) async {
    final api = ApiClient(baseUrl: 'http://unused');
    final state = AppState(
      authService: AuthService(api),
      iotService: _FakeIotService(),
    )..user = UserProfile(
        idUsuario: 'user-1',
        nombre: 'Test',
        usuario: 'test',
        estado: true,
        fechaCreacion: DateTime.utc(2026, 8, 11),
      );

    await state.createTimer('device-1', const {});
    expect(
      state.timersByDevice['device-1']!.single.estadoSincronizacion,
      'PENDING',
    );

    await tester.pump(const Duration(seconds: 1));
    await tester.pump();

    expect(
      state.timersByDevice['device-1']!.single.estadoSincronizacion,
      'SYNCED',
    );
  });
}
