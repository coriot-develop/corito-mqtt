import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/theme/app_styles.dart';
import '../../state/app_state.dart';
import '../../widgets/metric_card.dart';
import '../../widgets/page_frame.dart';
import '../../widgets/platform_header.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    return PageFrame(
      title: 'Home',
      child: LayoutBuilder(
        builder: (context, constraints) {
          final columns = constraints.maxWidth >= 900
              ? 3
              : constraints.maxWidth >= 520
                  ? 2
                  : 1;
          final cardWidth =
              (constraints.maxWidth - AppLayout.itemSpacing * (columns - 1)) /
                  columns;
          return ListView(
            children: [
              PlatformHeader(
                userName: state.user?.nombre ?? 'User',
                status:
                    state.usingFallback ? 'Offline preview' : 'Systems online',
              ),
              const SizedBox(height: AppLayout.sectionSpacing),
              Text(
                'Overview',
                style: AppTextStyles.sectionTitle(context),
              ),
              const SizedBox(height: AppLayout.itemSpacing),
              Wrap(
                spacing: AppLayout.itemSpacing,
                runSpacing: AppLayout.itemSpacing,
                children: [
                  SizedBox(
                    width: cardWidth,
                    child: MetricCard(
                      label: 'Applications',
                      value: '${state.applications.length}',
                      icon: Icons.apps_outlined,
                    ),
                  ),
                  SizedBox(
                    width: cardWidth,
                    child: MetricCard(
                      label: 'Devices',
                      value: '${state.deviceCount}',
                      icon: Icons.sensors_outlined,
                    ),
                  ),
                  SizedBox(
                    width: cardWidth,
                    child: const MetricCard(
                      label: 'Alerts',
                      value: '0',
                      icon: Icons.notifications_outlined,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: AppLayout.sectionSpacing),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'About CORIOT',
                        style: AppTextStyles.sectionTitle(context),
                      ),
                      const SizedBox(height: 8),
                      Text(
                        'CORIOT lets you monitor IoT applications, devices, '
                        'and sensor data from one place.',
                        style: Theme.of(context).textTheme.bodyMedium,
                      ),
                      const SizedBox(height: 8),
                      TextButton.icon(
                        onPressed: () => launchUrl(
                          Uri.parse(
                            'https://github.com/Juanmorales177809/'
                            'coriot-mqtt/blob/main/README.md',
                          ),
                          mode: LaunchMode.externalApplication,
                        ),
                        icon: const Icon(Icons.open_in_new),
                        label: const Text('Device setup guide on GitHub'),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}
