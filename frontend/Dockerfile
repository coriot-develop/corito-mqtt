FROM ghcr.io/cirruslabs/flutter:stable AS build

WORKDIR /app

COPY pubspec.yaml analysis_options.yaml ./
RUN flutter pub get

COPY . .
RUN flutter build web \
    --release \
    --pwa-strategy=none \
    --dart-define=API_BASE_URL=/api/v1

FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/build/web /usr/share/nginx/html
COPY flutter_service_worker.js /usr/share/nginx/html/flutter_service_worker.js

EXPOSE 80

HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
    CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
