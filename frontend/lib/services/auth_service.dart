import '../core/http/api_client.dart';
import '../models/user.dart';

class AuthService {
  AuthService(this._api);

  final ApiClient _api;

  Future<({UserProfile user, bool fallback})> login(
    String correo,
    String password,
  ) async {
    await _api.post('/auth/login', {'usuario': correo, 'password': password});
    return (user: await me(), fallback: false);
  }

  Future<UserProfile> me() async {
    final json = await _api.get('/auth/me') as Map<String, Object?>;
    return UserProfile.fromJson(json);
  }

  void logout() => _api.setBearerToken(null);
}
