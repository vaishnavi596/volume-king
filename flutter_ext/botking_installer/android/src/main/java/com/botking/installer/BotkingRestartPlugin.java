package com.botking.installer;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;

import androidx.annotation.NonNull;

import io.flutter.embedding.engine.plugins.FlutterPlugin;
import io.flutter.embedding.engine.plugins.activity.ActivityAware;
import io.flutter.embedding.engine.plugins.activity.ActivityPluginBinding;
import io.flutter.plugin.common.MethodCall;
import io.flutter.plugin.common.MethodChannel;

/** B550: "restart" = start the helper activity (own process) which ends this process and opens the app fresh. */
public class BotkingRestartPlugin implements FlutterPlugin, ActivityAware, MethodChannel.MethodCallHandler {
    private MethodChannel channel;
    private Context appContext;
    private Activity activity;

    @Override
    public void onAttachedToEngine(@NonNull FlutterPluginBinding binding) {
        appContext = binding.getApplicationContext();
        channel = new MethodChannel(binding.getBinaryMessenger(), "botking_restart");
        channel.setMethodCallHandler(this);
    }

    @Override
    public void onDetachedFromEngine(@NonNull FlutterPluginBinding binding) {
        if (channel != null) channel.setMethodCallHandler(null);
        channel = null;
    }

    @Override
    public void onMethodCall(@NonNull MethodCall call, @NonNull MethodChannel.Result result) {
        if (!"restart".equals(call.method)) {
            result.notImplemented();
            return;
        }
        Context ctx = activity != null ? activity : appContext;
        if (ctx == null) {
            result.success("no_context");
            return;
        }
        try {
            Intent helper = new Intent(ctx, BotkingPhoenixActivity.class);
            helper.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            helper.putExtra(BotkingPhoenixActivity.KEY_PID, android.os.Process.myPid());
            ctx.startActivity(helper);
            result.success("ok");
        } catch (Exception e) {
            result.success("error|" + e);
        }
    }

    @Override
    public void onAttachedToActivity(@NonNull ActivityPluginBinding binding) {
        activity = binding.getActivity();
    }

    @Override
    public void onDetachedFromActivityForConfigChanges() {
        activity = null;
    }

    @Override
    public void onReattachedToActivityForConfigChanges(@NonNull ActivityPluginBinding binding) {
        activity = binding.getActivity();
    }

    @Override
    public void onDetachedFromActivity() {
        activity = null;
    }
}
