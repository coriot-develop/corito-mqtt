import 'dart:html' as html;

Future<void> downloadExport(Uri uri) async {
  final anchor = html.AnchorElement(href: uri.toString())
    ..download = ''
    ..style.display = 'none';
  html.document.body?.append(anchor);
  anchor.click();
  anchor.remove();
}
