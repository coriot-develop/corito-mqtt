import 'package:flutter/material.dart';

abstract final class AppLayout {
  static const compactBreakpoint = 720.0;
  static const maxContentWidth = 1180.0;
  static const pagePadding = EdgeInsets.all(24);
  static const mobilePagePadding = EdgeInsets.all(16);
  static const cardPadding = EdgeInsets.all(20);
  static const compactCardPadding = EdgeInsets.all(16);
  static const sectionSpacing = 24.0;
  static const itemSpacing = 16.0;
  static const smallSpacing = 8.0;
  static const cardRadius = 20.0;
}

abstract final class AppTextStyles {
  static TextStyle sectionTitle(BuildContext context) => Theme.of(context)
      .textTheme
      .titleLarge!
      .copyWith(fontWeight: FontWeight.w700);

  static TextStyle technicalCode(BuildContext context) => Theme.of(context)
      .textTheme
      .bodyMedium!
      .copyWith(fontFamily: 'SpaceMono', fontWeight: FontWeight.w700);

  static TextStyle metricValue(BuildContext context) => Theme.of(context)
      .textTheme
      .displaySmall!
      .copyWith(fontWeight: FontWeight.w700, height: 1);

  static TextStyle metricLabel(BuildContext context) => Theme.of(context)
      .textTheme
      .labelLarge!
      .copyWith(fontWeight: FontWeight.w600);
}
