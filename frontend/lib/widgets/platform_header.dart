import 'package:flutter/material.dart';

import '../core/theme/app_styles.dart';

class PlatformHeader extends StatelessWidget {
  const PlatformHeader(
      {required this.userName, required this.status, super.key});

  final String userName;
  final String status;

  @override
  Widget build(BuildContext context) {
    final colorScheme = Theme.of(context).colorScheme;
    return Card(
      child: Padding(
        padding: AppLayout.cardPadding,
        child: LayoutBuilder(
          builder: (context, constraints) {
            final compact = constraints.maxWidth < 640;
            final identity = Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Image.asset(
                  'assets/images/Coriotlab_Isotipo_Black.png',
                  width: 52,
                  height: 52,
                  semanticLabel: 'Coriotlab',
                ),
                const SizedBox(width: AppLayout.itemSpacing),
                Flexible(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Hello, $userName',
                        style:
                            Theme.of(context).textTheme.headlineSmall?.copyWith(
                                  fontWeight: FontWeight.w700,
                                ),
                      ),
                      const SizedBox(height: AppLayout.smallSpacing / 2),
                      Text(
                        'Coriot IoT Platform',
                        style: Theme.of(context).textTheme.bodyLarge,
                      ),
                    ],
                  ),
                ),
              ],
            );
            final statusBadge = Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              decoration: BoxDecoration(
                color: colorScheme.tertiaryContainer,
                borderRadius: BorderRadius.circular(999),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(Icons.check_circle,
                      size: 18, color: colorScheme.onTertiaryContainer),
                  const SizedBox(width: AppLayout.smallSpacing),
                  Text(
                    status,
                    style: Theme.of(context).textTheme.labelLarge?.copyWith(
                          color: colorScheme.onTertiaryContainer,
                          fontWeight: FontWeight.w700,
                        ),
                  ),
                ],
              ),
            );
            if (compact) {
              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  identity,
                  const SizedBox(height: AppLayout.itemSpacing),
                  statusBadge,
                ],
              );
            }
            return Row(
              children: [
                Expanded(child: identity),
                statusBadge,
              ],
            );
          },
        ),
      ),
    );
  }
}
