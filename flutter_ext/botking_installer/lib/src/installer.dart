import 'dart:io' show Platform, exit;

import 'package:flet/flet.dart';
import 'package:flutter/services.dart' show MethodChannel, SystemNavigator;
import 'package:flutter/widgets.dart';
import 'package:open_filex/open_filex.dart';

class BotKingInstallerControl extends StatefulWidget {
  final Control? parent;
  final Control control;
  final Widget? nextChild;
  final FletControlBackend backend;

  const BotKingInstallerControl(
      {super.key,
      required this.parent,
      required this.control,
      required this.nextChild,
      required this.backend});

  @override
  State<BotKingInstallerControl> createState() =>
      _BotKingInstallerControlState();
}

class _BotKingInstallerControlState extends State<BotKingInstallerControl> {
  bool _subscribed = false;

  @override
  Widget build(BuildContext context) {
    if (!_subscribed) {
      _subscribed = true;
      widget.backend.subscribeMethods(widget.control.id,
          (methodName, args) async {
        switch (methodName) {
          case "install":
            // Android shows its own "allow installs from this app" screen the first time, then the install prompt.
            if (!Platform.isAndroid) return "not_android";
            try {
              final res = await OpenFilex.open(args["path"] ?? "",
                  type: "application/vnd.android.package-archive");
              return "${res.type}|${res.message}";
            } catch (e) {
              return "error|$e";
            }
          case "restart":
            // B550: native helper ends this process and opens the app fresh (staged OTA code is applied).
            if (!Platform.isAndroid) return "not_android";
            try {
              final res = await const MethodChannel("botking_restart")
                  .invokeMethod<String>("restart");
              return res ?? "no_result";
            } catch (e) {
              return "error|$e";
            }
          case "exit":
            // Close the activity and end the process so the next start is a cold start (new OTA code is applied).
            try {
              await SystemNavigator.pop();
            } catch (_) {}
            await Future.delayed(const Duration(milliseconds: 400));
            exit(0);
        }
        return null;
      });
    }
    return const SizedBox.shrink();
  }
}
