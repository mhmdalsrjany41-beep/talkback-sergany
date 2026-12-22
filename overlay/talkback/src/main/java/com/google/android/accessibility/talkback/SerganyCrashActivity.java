package com.google.android.accessibility.talkback;

import android.accessibilityservice.AccessibilityServiceInfo;
import android.app.Activity;
import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.app.AppOpsManager;
import android.content.ComponentName;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Bundle;
import android.os.Process;
import android.os.SystemClock;
import android.provider.Settings;
import android.view.accessibility.AccessibilityManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/**
 * Shows what Android thinks of this app's accessibility service, then the last recorded crash.
 *
 * On Android 11 the system refuses to bind an accessibility service whose app-op is not allowed,
 * and it refuses silently: nothing is logged in the app and the service is never created. The first
 * readings here are that app-op and the breadcrumb the service leaves behind, because between them
 * they say whether the service was ever created at all.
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

    guarded("App-op android:bind_accessibility_service", this::bindOpText);
    guarded("App-op android:access_accessibility", this::accessOpText);
    guarded("Whether the service was created, and when", this::breadcrumbText);
    guarded("Why Android last ended this app's process", this::exitReasonsText);
    guarded("enabled_accessibility_services, whole", this::enabledServicesText);
    guarded("accessibility_enabled", this::accessibilityEnabledText);
    guarded("Services the system says are installed", this::installedListText);
    guarded("Services the system says are enabled", this::enabledListText);
    guarded("Our service component, as the system has it", this::serviceInfoText);
    guarded("Our services that are running", this::runningText);
    guarded("Device", this::deviceText);
    guarded("Google TalkBack on this phone", this::googleTalkbackText);

    String crash = SerganyCrashLog.read(this);
    int runs = SerganyCrashLog.countCrashes(this);
    section(
        "Last crash",
        "recorder ran " + runs + (runs == 1 ? " time" : " times") + "\n"
            + (crash.isEmpty() ? NO_CRASH : crash));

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

  private String bindOpText() {
    return opLine(OP_BIND);
  }

  private String accessOpText() {
    return opLine(OP_ACCESS);
  }

  /**
   * Reads one app-op for this app. The op is passed as its public string, because the platform has
   * no public constant for these two; an op this platform does not know throws, and printing that
   * is what separates "denied" from "not an op here".
   */
  private String opLine(String op) {
    AppOpsManager ops = (AppOpsManager) getSystemService(APP_OPS_SERVICE);
    if (ops == null) {
      return "no app ops manager on this device";
    }
    try {
      int mode = ops.checkOpNoThrow(op, Process.myUid(), getPackageName());
      return mode + " " + modeName(mode);
    } catch (IllegalArgumentException e) {
      return "this platform does not know the op (" + e + ")";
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

  private String breadcrumbText() {
    String events = SerganyCrashLog.readServiceEvents(this);
    if (events.isEmpty()) {
      return "service created 0 times: no breadcrumb file, so the service has never run";
    }
    int created = 0;
    int connected = 0;
    String lastCreated = "";
    for (String line : events.split("\n")) {
      if (line.endsWith(" created")) {
        created++;
        lastCreated = line;
      } else if (line.endsWith(" connected")) {
        connected++;
      }
    }
    return "service created "
        + created
        + " times, connected "
        + connected
        + " times"
        + (lastCreated.isEmpty() ? "" : "\nlast created: " + lastCreated)
        + "\nthis process started at uptime "
        + Process.getStartUptimeMillis()
        + ", now "
        + SystemClock.uptimeMillis()
        + "\nwhole breadcrumb:\n"
        + events.trim();
  }

  private String exitReasonsText() {
    if (Build.VERSION.SDK_INT < 30) {
      return "exit reasons need API 30; this device is API " + Build.VERSION.SDK_INT;
    }
    ActivityManager activityManager = (ActivityManager) getSystemService(ACTIVITY_SERVICE);
    if (activityManager == null) {
      return "no activity manager on this device";
    }
    List<ApplicationExitInfo> reasons =
        activityManager.getHistoricalProcessExitReasons(getPackageName(), 0, 5);
    if (reasons.isEmpty()) {
      return "Android has no record of this app's process ending";
    }
    StringBuilder out = new StringBuilder();
    out.append("On API 30 a freezer kill is reported as SIGNALED or OTHER, so read the")
        .append(" description.\n");
    for (ApplicationExitInfo info : reasons) {
      out.append("reason ")
          .append(info.getReason())
          .append(' ')
          .append(reasonName(info.getReason()))
          .append(", pid ")
          .append(info.getPid())
          .append(", status ")
          .append(info.getStatus())
          .append(", at ")
          .append(stamp(info.getTimestamp()))
          .append(", description: ")
          .append(info.getDescription() == null ? "none" : info.getDescription())
          .append('\n');
      String trace = traceOf(info);
      if (!trace.isEmpty()) {
        out.append("  trace the system kept:\n").append(trace).append('\n');
      }
    }
    return out.toString().trim();
  }

  private static String reasonName(int reason) {
    switch (reason) {
      case ApplicationExitInfo.REASON_EXIT_SELF:
        return "EXIT_SELF";
      case ApplicationExitInfo.REASON_SIGNALED:
        return "SIGNALED";
      case ApplicationExitInfo.REASON_LOW_MEMORY:
        return "LOW_MEMORY";
      case ApplicationExitInfo.REASON_CRASH:
        return "CRASH";
      case ApplicationExitInfo.REASON_CRASH_NATIVE:
        return "CRASH_NATIVE";
      case ApplicationExitInfo.REASON_ANR:
        return "ANR";
      case ApplicationExitInfo.REASON_INITIALIZATION_FAILURE:
        return "INITIALIZATION_FAILURE";
      case ApplicationExitInfo.REASON_PERMISSION_CHANGE:
        return "PERMISSION_CHANGE";
      case ApplicationExitInfo.REASON_EXCESSIVE_RESOURCE_USAGE:
        return "EXCESSIVE_RESOURCE_USAGE";
      case ApplicationExitInfo.REASON_USER_REQUESTED:
        return "USER_REQUESTED";
      case ApplicationExitInfo.REASON_USER_STOPPED:
        return "USER_STOPPED";
      case ApplicationExitInfo.REASON_DEPENDENCY_DIED:
        return "DEPENDENCY_DIED";
      case ApplicationExitInfo.REASON_OTHER:
        return "OTHER";
      case ApplicationExitInfo.REASON_UNKNOWN:
        return "UNKNOWN";
      default:
        return "unnamed reason";
    }
  }

  private static String stamp(long timeMillis) {
    return new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(new Date(timeMillis));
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

  private String installedListText() {
    AccessibilityManager manager = manager();
    if (manager == null) {
      return "no accessibility manager on this device";
    }
    return listText(manager.getInstalledAccessibilityServiceList());
  }

  private String enabledListText() {
    AccessibilityManager manager = manager();
    if (manager == null) {
      return "no accessibility manager on this device";
    }
    return listText(
        manager.getEnabledAccessibilityServiceList(AccessibilityServiceInfo.FEEDBACK_ALL_MASK));
  }

  private String listText(List<AccessibilityServiceInfo> services) {
    StringBuilder out = new StringBuilder();
    int ours = 0;
    for (AccessibilityServiceInfo info : services) {
      if (info == null || info.getResolveInfo() == null) {
        continue;
      }
      ServiceInfo service = info.getResolveInfo().serviceInfo;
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

  /**
   * The trace the system kept for this exit, when it kept one. It comes from the platform rather
   * than from our handler, so it covers a crash that happened before the handler was installed.
   */
  private static String traceOf(ApplicationExitInfo info) {
    java.io.InputStream stream = null;
    try {
      stream = info.getTraceInputStream();
      if (stream == null) {
        return "";
      }
      byte[] data = new byte[4096];
      int read = 0;
      while (read < data.length) {
        int count = stream.read(data, read, data.length - read);
        if (count < 0) {
          break;
        }
        read += count;
      }
      return new String(data, 0, read, "UTF-8").trim();
    } catch (Throwable e) {
      return "could not be read: " + e;
    } finally {
      if (stream != null) {
        try {
          stream.close();
        } catch (Throwable ignored) {
          // Nothing to close.
        }
      }
    }
  }

  /** Whether Google's TalkBack is a system app here, which decides what its working proves. */
  private String googleTalkbackText() {
    String google = "com.google.android.marvin.talkback";
    try {
      ApplicationInfo info = getPackageManager().getApplicationInfo(google, 0);
      PackageInfo packageInfo = getPackageManager().getPackageInfo(google, 0);
      boolean system =
          (info.flags & ApplicationInfo.FLAG_SYSTEM) != 0
              || (info.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) != 0;
      return "installed: yes\nsystem app: " + system + "\nversionName: " + packageInfo.versionName;
    } catch (PackageManager.NameNotFoundException e) {
      return "not installed";
    }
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
