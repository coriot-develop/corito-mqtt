import 'package:url_launcher/url_launcher.dart';

Future<void> downloadExport(Uri uri) async {
  final launched = await launchUrl(
    uri,
    mode: LaunchMode.externalApplication,
  );
  if (!launched) {
    throw StateError('The download could not be opened on this device.');
  }
}
