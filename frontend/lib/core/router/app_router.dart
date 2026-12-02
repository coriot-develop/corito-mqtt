import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../../models/application.dart';
import '../../models/device.dart';
import '../../screens/automation/automation_screen.dart';
import '../../screens/applications/application_detail_screen.dart';
import '../../screens/applications/applications_screen.dart';
import '../../screens/auth/login_screen.dart';
import '../../screens/dashboard/dashboard_screen.dart';
import '../../screens/dashboard/dashboard_detail_screen.dart';
import '../../models/dashboard.dart';
import '../../screens/devices/device_detail_screen.dart';
import '../../screens/home/home_screen.dart';
import '../../screens/profile/profile_screen.dart';
import '../../state/app_state.dart';
import '../../widgets/adaptive_shell.dart';

final _rootNavigatorKey = GlobalKey<NavigatorState>();

final appRouter = GoRouter(
  navigatorKey: _rootNavigatorKey,
  initialLocation: '/login',
  redirect: (context, state) {
    final authenticated = context.read<AppState>().authenticated;
    final atLogin = state.matchedLocation == '/login';
    if (!authenticated && !atLogin) return '/login';
    if (authenticated && atLogin) return '/home';
    return null;
  },
  routes: [
    GoRoute(path: '/login', builder: (_, __) => const LoginScreen()),
    StatefulShellRoute.indexedStack(
      builder: (context, state, navigationShell) => AdaptiveShell(
        navigationShell: navigationShell,
      ),
      branches: [
        StatefulShellBranch(
          routes: [
            GoRoute(path: '/home', builder: (_, __) => const HomeScreen())
          ],
        ),
        StatefulShellBranch(
          routes: [
            GoRoute(
              path: '/dashboard',
              builder: (_, __) => const DashboardScreen(),
              routes: [
                GoRoute(
                  path: ':id',
                  builder: (_, state) => DashboardDetailScreen(
                    dashboard: state.extra! as IotDashboard,
                  ),
                ),
              ],
            ),
          ],
        ),
        StatefulShellBranch(
          routes: [
            GoRoute(
              path: '/applications',
              builder: (_, __) => const ApplicationsScreen(),
              routes: [
                GoRoute(
                  path: ':id',
                  builder: (_, state) => ApplicationDetailScreen(
                    application: state.extra! as IotApplication,
                  ),
                ),
              ],
            ),
          ],
        ),
        StatefulShellBranch(
          routes: [
            GoRoute(
              path: '/automation',
              builder: (_, __) => const AutomationScreen(),
            ),
          ],
        ),
        StatefulShellBranch(
          routes: [
            GoRoute(path: '/profile', builder: (_, __) => const ProfileScreen())
          ],
        ),
      ],
    ),
    GoRoute(
      parentNavigatorKey: _rootNavigatorKey,
      path: '/devices/:id',
      builder: (_, state) => DeviceDetailScreen(device: state.extra! as Device),
    ),
  ],
);
