# Biblioteca CoriotMQTT

Biblioteca para establecer una conexión MQTT, publicar datos y recibir mensajes
mediante suscripción. No administra
WiFi ni otra conexión de red: recibe un objeto Arduino `Client` ya conectado.

## Dependencias

Instala `PubSubClient` de Nick O'Leary y `ArduinoJson` desde el gestor de
bibliotecas del Arduino IDE. Los ejemplos usan además `WiFi` y `Preferences`,
incluidas con el paquete ESP32.

## Uso

1. Copia la carpeta `Biblioteca` dentro de la carpeta `libraries` de Arduino,
   renombrándola como `CoriotMQTT`.
2. Reinicia el Arduino IDE.
3. Abre `EjemploCoriotMQTT.ino`.
4. En `EjemploCoriotMQTT.ino`, configura el WiFi, `APPLICATION_CODE`,
   `DEVICE_CODE` y las mediciones. El código del dispositivo debe coincidir con
   el registrado en la aplicación CORIOT.
5. Selecciona una placa ESP32, compila y carga el programa.

El ejemplo de telemetría se conecta al broker `emqx.coriotlab.co:1883` sin
credenciales MQTT y publica cada 10 segundos en
`coriot/{codigoAplicacion}/{tipoDatos}`. Envía un JSON CORIOT con `device_code`,
timestamp UTC y los campos de `measurements`; reemplaza los valores de muestra
por las lecturas reales del sensor. La aplicación debe existir y el código de
dispositivo debe coincidir para que CORIOT asocie las mediciones correctamente.

Para recibir comandos CORIOT abre `EjemploRecibirComandos.ino`. Este ejemplo se
suscribe a `coriot/{codigoAplicacion}/commands`, persiste temporizadores en la
memoria NVS del ESP32, ejecuta el actuador y confirma el resultado. Requiere
además la biblioteca `ArduinoJson`.

La suscripción configurada mediante `subscribe()` se restaura automáticamente
después de una reconexión MQTT. Debe llamarse `loop()` continuamente para que
PubSubClient pueda entregar los mensajes al callback.
