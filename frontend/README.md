# Coriot Flutter

Cliente Material 3 para Android, web y Windows.

La paleta reutilizable está en `lib/core/theme/app_colors.dart`. Los logos,
iconos y la familia Space Mono se registran desde `assets/` en `pubspec.yaml`.

## Docker

Desde la raíz del proyecto, la versión web se construye y levanta junto con
los demás servicios:

```bash
docker compose up -d --build frontend
```

Queda disponible en `http://localhost:8088`. Nginx sirve la aplicación y
redirige `/api/v1` internamente al servicio `backend`.

## Preparación

Instala Flutter y, desde esta carpeta, ejecuta:

```bash
flutter create --platforms=android,web,windows .
flutter pub get
flutter analyze
flutter test
```

El primer comando completa los artefactos de plataforma administrados por el
SDK sin reemplazar el código de `lib/`.

## Ejecutar

Web o Windows contra la API local:

```bash
flutter run -d chrome --dart-define=API_BASE_URL=http://localhost:8000/api/v1
```

Android Emulator usa la dirección especial del host:

```bash
flutter run -d android --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1
```

Los datos simulados están aislados en `lib/data/mock/` y solo se utilizan si
una llamada a la API falla. La interfaz muestra un aviso mientras el fallback
está activo.

`POST /auth/login` se consume sin asumir campos no documentados en su respuesta;
después se consulta `GET /auth/me`. Si el backend retorna un JWT en vez de usar
sesión/cookie, adapta únicamente `AuthService` y `ApiClient.setBearerToken` al
nombre de campo definido por el contrato real.
