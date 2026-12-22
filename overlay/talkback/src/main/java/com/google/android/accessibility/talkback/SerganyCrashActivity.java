package com.google.android.accessibility.talkback;

import android.accessibilityservice.AccessibilityServiceInfo;
import android.app.Activity;
import android.content.ComponentName;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.view.accessibility.AccessibilityManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/**
 * Shows the last recorded crash and what the system thinks of this app's accessibility service.
 *
 * The crash text says whether our own code fell over. The rest says whether Android holds the
 * service at all: what this app declares, what the accessibility manager reports, what is written
 * in the secure settings, and whether the app or the service has been disabled. Every reading is
 * printed as plain text, so it can be read aloud and compared with another screen reader on the
 * same phone.
 */
public class SerganyCrashActivity extends Activity {

  private static final String SERVICE_CLASS = "com.google.android.marvin.talkback.TalkBackService";

  private static final String NO_CRASH =
      "No crash recorded yet. Turn TalkBack Sergany on in Accessibility settings, then open this"
          + " screen again to read what went wrong.";

  private final StringBuilder report = new StringBuilder();

  @Override
  protected void onCreate(Bundle savedInstanceState) {
    super.onCreate(savedInstanceState);

    String crash = SerganyCrashLog.read(this);
    section("Last crash", crash.isEmpty() ? NO_CRASH : crash);
    guarded("Build", this::buildText);
    guarded("Our service, as this app names it", this::ownComponentText);
    guarded("What this app declares", this::declaredServiceText);
    guarded("What the accessibility manager reports", this::managerText);
    guarded("What is written in the secure settings", this::settingsText);
    guarded("Whether Android holds the service", this::componentStateText);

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

  private String buildText() throws Exception {
    PackageInfo info = getPackageManager().getPackageInfo(getPackageName(), 0);
    ApplicationInfo app = getApplicationInfo();
    return "package: "
        + getPackageName()
        + "\nversionName: "
        + info.versionName
        + "\nversionCode: "
        + info.versionCode
        + "\ntargetSdk: "
        + app.targetSdkVersion
        + "\nphone: "
        + Build.MANUFACTURER
        + " "
        + Build.MODEL
        + ", Android "
        + Build.VERSION.RELEASE
        + ", API "
        + Build.VERSION.SDK_INT;
  }

  private String ownComponentText() {
    ComponentName component = new ComponentName(getPackageName(), SERVICE_CLASS);
    return "long form: "
        + component.flattenToString()
        + "\nshort form: "
        + component.flattenToShortString();
  }

  /** What our own package declares, read back from our own installed manifest. */
  private String declaredServiceText() throws Exception {
    PackageInfo info =
        getPackageManager().getPackageInfo(getPackageName(), PackageManager.GET_SERVICES);
    StringBuilder out = new StringBuilder();
    if (info.services == null || info.services.length == 0) {
      return "this app declares no services";
    }
    for (ServiceInfo service : info.services) {
      out.append(service.name)
          .append(service.enabled ? " (enabled)" : " (disabled)")
          .append('\n');
    }
    return out.toString().trim();
  }

  private String managerText() {
    AccessibilityManager manager =
        (AccessibilityManager) getSystemService(ACCESSIBILITY_SERVICE);
    if (manager == null) {
      return "no accessibility manager on this device";
    }
    StringBuilder out = new StringBuilder();
    out.append("accessibility enabled: ").append(manager.isEnabled()).append('\n');
    out.append("touch exploration: ").append(manager.isTouchExplorationEnabled()).append('\n');

    out.append("installed services the system lists:\n");
    int ours = 0;
    for (AccessibilityServiceInfo info : manager.getInstalledAccessibilityServiceList()) {
      if (info.getResolveInfo() == null || info.getResolveInfo().serviceInfo == null) {
        continue;
      }
      ServiceInfo service = info.getResolveInfo().serviceInfo;
      boolean mine = getPackageName().equals(service.packageName);
      if (mine) {
        ours++;
      }
      out.append(mine ? "  ours: " : "  ")
          .append(service.packageName)
          .append('/')
          .append(service.name)
          .append('\n');
    }
    if (ours == 0) {
      out.append("  (our service is not in that list)\n");
    }

    out.append("enabled services the manager reports:\n");
    int enabledOurs = 0;
    for (AccessibilityServiceInfo info : manager.getEnabledAccessibilityServiceList(
        AccessibilityServiceInfo.FEEDBACK_ALL_MASK)) {
      if (info.getResolveInfo() == null || info.getResolveInfo().serviceInfo == null) {
        continue;
      }
      ServiceInfo service = info.getResolveInfo().serviceInfo;
      boolean mine = getPackageName().equals(service.packageName);
      if (mine) {
        enabledOurs++;
      }
      out.append(mine ? "  ours: " : "  ")
          .append(service.packageName)
          .append('/')
          .append(service.name)
          .append('\n');
    }
    if (enabledOurs == 0) {
      out.append("  (our service is not in that list)\n");
    }
    return out.toString().trim();
  }

  private String settingsText() {
    String services =
        Settings.Secure.getString(
            getContentResolver(), Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
    int enabled =
        Settings.Secure.getInt(getContentResolver(), Settings.Secure.ACCESSIBILITY_ENABLED, -1);
    return "accessibility_enabled: "
        + enabled
        + "\nenabled_accessibility_services: "
        + (services == null ? "null" : services);
  }

  /** Whether Android has stopped the app or disabled the service component. */
  private String componentStateText() throws Exception {
    ApplicationInfo app = getPackageManager().getApplicationInfo(getPackageName(), 0);
    boolean stopped = (app.flags & ApplicationInfo.FLAG_STOPPED) != 0;
    int state = getPackageManager().getComponentEnabledSetting(
        new ComponentName(getPackageName(), SERVICE_CLASS));
    String stateName;
    switch (state) {
      case PackageManager.COMPONENT_ENABLED_STATE_ENABLED:
        stateName = "enabled";
        break;
      case PackageManager.COMPONENT_ENABLED_STATE_DISABLED:
        stateName = "disabled";
        break;
      case PackageManager.COMPONENT_ENABLED_STATE_DISABLED_USER:
        stateName = "disabled by the user";
        break;
      case PackageManager.COMPONENT_ENABLED_STATE_DISABLED_UNTIL_USED:
        stateName = "disabled until used";
        break;
      default:
        stateName = "default, as the manifest declares it";
        break;
    }
    return "app stopped by Android: "
        + stopped
        + "\nservice component setting: "
        + stateName;
  }
}
