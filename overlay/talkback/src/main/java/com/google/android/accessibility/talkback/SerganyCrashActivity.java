package com.google.android.accessibility.talkback;

import android.accessibilityservice.AccessibilityServiceInfo;
import android.app.Activity;
import android.app.ActivityManager;
import android.app.AppOpsManager;
import android.content.ComponentName;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Bundle;
import android.os.Process;
import android.provider.Settings;
import android.view.accessibility.AccessibilityManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.List;

/**
 * Shows what Android thinks of this app's accessibility service, then the last recorded crash.
 *
 * On Android 11 the system refuses to bind an accessibility service whose app-op is not allowed,
 * and it refuses silently: nothing is logged in the app and the service is never created. The first
 * reading here is that app-op, because it decides whether any further build can help.
 */
public class SerganyCrashActivity extends Activity {

  private static final String SERVICE_CLASS = "com.google.android.marvin.talkback.TalkBackService";

  private static final String OP_BIND = "android:bind_accessibility_service";
  private static final String OP_ACCESS = "android:access_accessibility";

  private static final String NO_CRASH =
      "No crash recorded yet. Turn TalkBack Sergany on in Accessibility settings, then open this"
          + " screen again to read what went wrong.";

  private final StringBuilder report = new StringBuilder();

  @Override
  protected void onCreate(Bundle savedInstanceState) {
    super.onCreate(savedInstanceState);

    guarded("The app-op that decides whether the service may bind", this::appOpsText);
    guarded("Our service, as this app names it", this::ownComponentText);
    guarded("enabled_accessibility_services, whole", this::enabledServicesText);
    guarded("accessibility_enabled", this::accessibilityEnabledText);
    guarded("Services the system says are enabled", this::enabledListText);
    guarded("Services the system says are installed", this::installedListText);
    guarded("Our service component, as the system has it", this::serviceInfoText);
    guarded("Our services that are running", this::runningText);
    guarded("Device", this::deviceText);

    String crash = SerganyCrashLog.read(this);
    section("Last crash", crash.isEmpty() ? NO_CRASH : crash);

    TextView text = new TextView(this);
    text.setText(report.toString());
    text.setTextIsSelectable(true);
    text.setPadding(48, 48, 48, 48);

    ScrollView scroll = new ScrollView(this);
    scroll.addView(text);

    Button clear = new Button(this);
    clear.setText("Clear the crash report");
    clear.setOnClickListener(
        view -> {
          SerganyCrashLog.clear(this);
          recreate();
        });

    LinearLayout layout = new LinearLayout(this);
    layout.setOrientation(LinearLayout.VERTICAL);
    layout.addView(
        scroll, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));
    layout.addView(clear);
    setContentView(layout);
  }

  private interface Reading {
    String read() throws Exception;
  }

  /** Adds one reading, or the reason it could not be read, and never lets it stop the screen. */
  private void guarded(String title, Reading reading) {
    try {
      section(title, reading.read());
    } catch (Exception e) {
      section(title, "could not be read: " + e);
    }
  }

  private void section(String title, String body) {
    report.append("\n== ").append(title).append(" ==\n").append(body).append('\n');
  }

  private String appOpsText() {
    AppOpsManager ops = (AppOpsManager) getSystemService(APP_OPS_SERVICE);
    if (ops == null) {
      return "no app ops manager on this device";
    }
    return opLine(ops, OP_BIND) + "\n" + opLine(ops, OP_ACCESS);
  }

  private String opLine(AppOpsManager ops, String op) {
    try {
      int mode = ops.checkOpNoThrow(op, Process.myUid(), getPackageName());
      return op + ": " + mode + " " + modeName(mode);
    } catch (IllegalArgumentException e) {
      return op + ": this platform does not know the op (" + e + ")";
    }
  }

  private static String modeName(int mode) {
    switch (mode) {
      case AppOpsManager.MODE_ALLOWED:
        return "MODE_ALLOWED";
      case AppOpsManager.MODE_IGNORED:
        return "MODE_IGNORED";
      case AppOpsManager.MODE_ERRORED:
        return "MODE_ERRORED";
      case AppOpsManager.MODE_DEFAULT:
        return "MODE_DEFAULT";
      default:
        return "unknown mode";
    }
  }

  private String ownComponentText() {
    ComponentName component = new ComponentName(getPackageName(), SERVICE_CLASS);
    return "long form: "
        + component.flattenToString()
        + "\nshort form: "
        + component.flattenToShortString();
  }

  private String enabledServicesText() {
    String services =
        Settings.Secure.getString(
            getContentResolver(), Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
    return services == null ? "null" : services;
  }

  private String accessibilityEnabledText() {
    return String.valueOf(
        Settings.Secure.getInt(
            getContentResolver(), Settings.Secure.ACCESSIBILITY_ENABLED, -1));
  }

  private AccessibilityManager manager() {
    return (AccessibilityManager) getSystemService(ACCESSIBILITY_SERVICE);
  }

  private String enabledListText() {
    AccessibilityManager manager = manager();
    if (manager == null) {
      return "no accessibility manager on this device";
    }
    StringBuilder out = new StringBuilder();
    int ours = 0;
    for (AccessibilityServiceInfo info :
        manager.getEnabledAccessibilityServiceList(AccessibilityServiceInfo.FEEDBACK_ALL_MASK)) {
      ServiceInfo service = serviceOf(info);
      if (service == null) {
        continue;
      }
      boolean mine = getPackageName().equals(service.packageName);
      if (mine) {
        ours++;
      }
      out.append(mine ? "ours: " : "")
          .append(service.packageName)
          .append('/')
          .append(service.name)
          .append('\n');
    }
    if (ours == 0) {
      out.append("our service is not in this list\n");
    }
    return out.toString().trim();
  }

  private String installedListText() {
    AccessibilityManager manager = manager();
    if (manager == null) {
      return "no accessibility manager on this device";
    }
    StringBuilder out = new StringBuilder();
    int ours = 0;
    for (AccessibilityServiceInfo info : manager.getInstalledAccessibilityServiceList()) {
      ServiceInfo service = serviceOf(info);
      if (service == null) {
        continue;
      }
      boolean mine = getPackageName().equals(service.packageName);
      if (mine) {
        ours++;
      }
      out.append(mine ? "ours: " : "")
          .append(service.packageName)
          .append('/')
          .append(service.name)
          .append('\n');
    }
    if (ours == 0) {
      out.append("our service is not in this list\n");
    }
    return out.toString().trim();
  }

  private static ServiceInfo serviceOf(AccessibilityServiceInfo info) {
    if (info == null || info.getResolveInfo() == null) {
      return null;
    }
    return info.getResolveInfo().serviceInfo;
  }

  private String serviceInfoText() throws Exception {
    ComponentName component = new ComponentName(getPackageName(), SERVICE_CLASS);
    ServiceInfo info = getPackageManager().getServiceInfo(component, 0);
    ApplicationInfo app = getPackageManager().getApplicationInfo(getPackageName(), 0);
    int setting = getPackageManager().getComponentEnabledSetting(component);
    return "enabled: "
        + info.enabled
        + "\nexported: "
        + info.exported
        + "\npermission: "
        + info.permission
        + "\ncomponent setting: "
        + componentSettingName(setting)
        + "\napp stopped by Android: "
        + ((app.flags & ApplicationInfo.FLAG_STOPPED) != 0);
  }

  private static String componentSettingName(int setting) {
    switch (setting) {
      case PackageManager.COMPONENT_ENABLED_STATE_ENABLED:
        return "enabled";
      case PackageManager.COMPONENT_ENABLED_STATE_DISABLED:
        return "disabled";
      case PackageManager.COMPONENT_ENABLED_STATE_DISABLED_USER:
        return "disabled by the user";
      case PackageManager.COMPONENT_ENABLED_STATE_DISABLED_UNTIL_USED:
        return "disabled until used";
      default:
        return "default, as the manifest declares it";
    }
  }

  @SuppressWarnings("deprecation")
  private String runningText() {
    ActivityManager activityManager = (ActivityManager) getSystemService(ACTIVITY_SERVICE);
    if (activityManager == null) {
      return "no activity manager on this device";
    }
    List<ActivityManager.RunningServiceInfo> running =
        activityManager.getRunningServices(Integer.MAX_VALUE);
    StringBuilder out = new StringBuilder();
    int ours = 0;
    for (ActivityManager.RunningServiceInfo info : running) {
      if (info.service != null && getPackageName().equals(info.service.getPackageName())) {
        ours++;
        out.append("running: ").append(info.service.flattenToShortString()).append('\n');
      }
    }
    if (ours == 0) {
      out.append("none of our services are running\n");
    }
    return out.toString().trim();
  }

  @SuppressWarnings("deprecation")
  private String deviceText() throws Exception {
    PackageInfo info = getPackageManager().getPackageInfo(getPackageName(), 0);
    return Build.MANUFACTURER
        + " "
        + Build.BRAND
        + " "
        + Build.MODEL
        + ", Android "
        + Build.VERSION.RELEASE
        + ", API "
        + Build.VERSION.SDK_INT
        + "\npackage: "
        + getPackageName()
        + "\nversionName: "
        + info.versionName
        + "\nversionCode: "
        + info.versionCode
        + "\ntargetSdk: "
        + getApplicationInfo().targetSdkVersion;
  }
}
