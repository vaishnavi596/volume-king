package com.botking.installer;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;

/** B550: runs in its own ":phoenix" process for a moment - ends the old app process, opens the app fresh, then ends itself. */
public class BotkingPhoenixActivity extends Activity {
    static final String KEY_PID = "botking_main_pid";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        int pid = getIntent().getIntExtra(KEY_PID, -1);
        if (pid > 0 && pid != android.os.Process.myPid()) {
            android.os.Process.killProcess(pid);
        }
        Intent main = getPackageManager().getLaunchIntentForPackage(getPackageName());
        if (main != null) {
            main.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
            startActivity(main);
        }
        finish();
        Runtime.getRuntime().exit(0);
    }
}
