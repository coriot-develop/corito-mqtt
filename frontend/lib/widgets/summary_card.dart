import 'package:flutter/material.dart';

import '../core/theme/app_styles.dart';

class SummaryCard extends StatelessWidget {
  const SummaryCard(
      {required this.label,
      required this.value,
      required this.icon,
      super.key});

  final String label;
  final String value;
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: AppLayout.cardPadding,
        child: Row(
          children: [
            CircleAvatar(child: Icon(icon)),
            const SizedBox(width: AppLayout.itemSpacing),
            Column(
              mainAxisAlignment: MainAxisAlignment.center,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(value, style: AppTextStyles.metricValue(context)),
                Text(label, style: AppTextStyles.metricLabel(context)),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
