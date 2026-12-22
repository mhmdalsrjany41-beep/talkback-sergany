"""Adds the crash recorder and its launcher screen, so a build that will not start can say why.

The two Java files are plain source, so they live in overlay/ with the rest of the fork files; this
module puts them in place and wires them into the application and the manifest.

Nothing is swallowed. The handler records the crash and then passes it to the handler that was
already installed, so a build that would have crashed still crashes.
"""

import pathlib

APPLICATION = (
    'talkback/src/main/java/com/google/android/accessibility/talkback/TalkBackApplication.java'
)

MANIFEST_ACTIVITY = '''    <application
        android:supportsRtl="true">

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

    overlay = fork / 'overlay' / 'talkback'
    sources = sorted(overlay.rglob('SerganyCrash*.java'))
    assert len(sources) == 2, 'expected the two crash files, found %d' % len(sources)
    for source in sources:
        target = root / source.relative_to(overlay)
        assert not target.exists(), 'would replace an upstream file: %s' % target
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source.read_text(encoding='utf-8'), encoding='utf-8')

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

    sub('talkback/src/main/AndroidManifest.xml',
        '    <application\n        android:supportsRtl="true">\n',
        MANIFEST_ACTIVITY)
