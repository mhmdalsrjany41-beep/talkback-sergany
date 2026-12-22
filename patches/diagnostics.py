"""Adds the crash recorder and its launcher screen, so a build that will not start can say why.

The two Java files are plain source, so they live in overlay/ with the rest of the fork files, at the
path they take in the tree; this module copies them in and wires them into the application and the
manifest.

Nothing is swallowed. The handler records the crash and then passes it to the handler that was
already installed, so a build that would have crashed still crashes.
"""

import pathlib

APPLICATION = (
    'talkback/src/main/java/com/google/android/accessibility/talkback/TalkBackApplication.java'
)

TALKBACK_SERVICE = (
    'talkback/src/main/java/com/google/android/accessibility/talkback/TalkBackService.java'
)

MANIFEST_ACTIVITY = '''    <application
        android:supportsRtl="true">

        <!-- Reads back the last crash, so a build that will not start can be asked why. -->
        <activity
            android:name="com.google.android.accessibility.talkback.SerganyCrashActivity"
            android:exported="true"
            android:label="@string/talkback_title">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
'''


def apply(root, fork):
    """Copies the recorder into the tree at root and wires it in."""
    root = pathlib.Path(root)
    fork = pathlib.Path(fork)

    def sub(path, old, new):
        p = root / path
        s = p.read_text(encoding='utf-8')
        assert old in s, 'pattern missing in %s: %r' % (path, old[:80])
        p.write_text(s.replace(old, new, 1), encoding='utf-8')

    # overlay/ mirrors the tree from the module down, so a file at overlay/talkback/src/... lands at
    # src/talkback/src/....
    overlay = fork / 'overlay'
    sources = sorted(overlay.rglob('SerganyCrash*.java'))
    assert len(sources) == 2, 'expected the two crash files, found %d' % len(sources)
    for source in sources:
        target = root / source.relative_to(overlay)
        text = source.read_text(encoding='utf-8')
        if target.exists():
            # The feature build copies overlay/ itself before this runs.
            assert target.read_text(encoding='utf-8') == text, (
                'would replace an upstream file: %s' % target)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding='utf-8')

    sub(APPLICATION,
        'import com.google.android.accessibility.talkback.training.PageConfigMapperImpl;',
        'import android.content.Context;\n'
        'import com.google.android.accessibility.talkback.training.PageConfigMapperImpl;')

    sub(APPLICATION,
        'public class TalkBackApplication extends SplitCompatApplication {\n',
        'public class TalkBackApplication extends SplitCompatApplication {\n\n'
        '  @Override\n'
        '  protected void attachBaseContext(Context base) {\n'
        '    super.attachBaseContext(base);\n'
        '    SerganyCrashLog.install(base);\n'
        '  }\n')

    # The breadcrumb: one line each time the service is loaded, created or connected, so the screen
    # can say whether Android ever started it, and whether it got as far as onCreate. This file is in
    # the same package, so no import is needed.
    sub(TALKBACK_SERVICE,
        'public class TalkBackService extends AccessibilityServiceCompat\n'
        '    implements Thread.UncaughtExceptionHandler, SpeechController.Delegate {\n',
        'public class TalkBackService extends AccessibilityServiceCompat\n'
        '    implements Thread.UncaughtExceptionHandler, SpeechController.Delegate {\n\n'
        '  static {\n'
        '    // Runs before any Context exists, so it is the earliest thing the service can say.\n'
        '    SerganyCrashLog.noteServiceEventStatic("service class loaded");\n'
        '  }\n')

    sub(TALKBACK_SERVICE,
        '  public void onCreate() {\n'
        '    bootReceiver = new BootReceiver();\n',
        '  public void onCreate() {\n'
        '    SerganyCrashLog.noteServiceEvent(this, "created");\n'
        '    bootReceiver = new BootReceiver();\n')

    sub(TALKBACK_SERVICE,
        '  protected void onServiceConnected() {\n'
        '    super.onServiceConnected();\n',
        '  protected void onServiceConnected() {\n'
        '    super.onServiceConnected();\n'
        '    SerganyCrashLog.noteServiceEvent(this, "connected");\n')

    sub('talkback/src/main/AndroidManifest.xml',
        '    <application\n        android:supportsRtl="true">\n',
        MANIFEST_ACTIVITY)
