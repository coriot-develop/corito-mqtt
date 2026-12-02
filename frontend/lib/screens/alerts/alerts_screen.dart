import 'package:flutter/material.dart';

import '../../widgets/page_frame.dart';

class AlertsScreen extends StatelessWidget {
  const AlertsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const PageFrame(
      title: 'Alerts',
      child: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.notifications_none, size: 64),
            SizedBox(height: 16),
            Text('No hay alertas'),
            SizedBox(height: 6),
            Text('Las alertas de tus dispositivos aparecerán aquí.'),
          ],
        ),
      ),
    );
  }
}
