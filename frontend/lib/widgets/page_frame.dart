import 'package:flutter/material.dart';

import '../core/theme/app_styles.dart';

class PageFrame extends StatelessWidget {
  const PageFrame(
      {required this.title, required this.child, this.actions, super.key});

  final String title;
  final Widget child;
  final List<Widget>? actions;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(title), actions: actions),
      body: Center(
        child: ConstrainedBox(
          constraints:
              const BoxConstraints(maxWidth: AppLayout.maxContentWidth),
          child: LayoutBuilder(
            builder: (context, constraints) => Padding(
              padding:
                  MediaQuery.sizeOf(context).width < AppLayout.compactBreakpoint
                      ? AppLayout.mobilePagePadding
                      : AppLayout.pagePadding,
              child: child,
            ),
          ),
        ),
      ),
    );
  }
}
