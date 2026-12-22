"""The packaging edits every build of the fork needs, whatever features it carries.

Two builds share this: the stock build, which carries the rename and nothing else, and the feature
build. It renames the app, takes the version code from CI, and signs with the release key, so both
install over each other and over the Play Store build.
"""

import pathlib


def apply(root):
    """Applies the packaging edits inside the upstream tree at root."""
    root = pathlib.Path(root)

    def sub(path, old, new):
        p = root / path
        s = p.read_text(encoding='utf-8')
        assert old in s, 'pattern missing in %s: %r' % (path, old[:80])
        p.write_text(s.replace(old, new, 1), encoding='utf-8')

    sub('shared.gradle',
        'talkbackApplicationId = "com.android.talkback"',
        'talkbackApplicationId = "com.sergany.talkback"')

    sub('talkback/src/main/res/values/strings.xml',
        '>TalkBack_TfP<',
        '>TalkBack Sergany<')

    sub('gradle.properties',
        'org.gradle.parallel=true',
        'org.gradle.parallel=true\nkotlin.jvm.target.validation.mode=warning')

    # Values are computed as plain variables first: a command expression such as
    # "versionCode (expr).toInteger()" binds .toInteger() to the void result of the
    # setter, which is a Groovy trap and broke the first build attempt.
    sub('build.gradle',
        "final BUILD_TIMESTAMP = new Date().format('yyyy_MM_dd_HHmm')",
        "final BUILD_TIMESTAMP = new Date().format('yyyy_MM_dd_HHmm')\n"
        'final TB_VERSION_CODE = (System.getenv("TB_VERSION_CODE") ?: "1").toInteger()\n'
        'final TB_KEYSTORE = System.getenv("TB_KEYSTORE")\n'
        'final TB_KEYSTORE_PASSWORD = System.getenv("TB_KEYSTORE_PASSWORD")\n'
        'final TB_KEY_ALIAS = System.getenv("TB_KEY_ALIAS") ?: "talkback"\n'
        'final TB_KEY_PASSWORD = System.getenv("TB_KEY_PASSWORD")')

    sub('build.gradle',
        '        applicationId talkbackApplicationId\n',
        '        applicationId talkbackApplicationId\n'
        '        versionCode TB_VERSION_CODE\n')

    sub('build.gradle',
        '    productFlavors {\n        phone {',
        '    signingConfigs {\n'
        '        release {\n'
        '            if (TB_KEYSTORE) {\n'
        '                storeFile file(TB_KEYSTORE)\n'
        '                storePassword TB_KEYSTORE_PASSWORD\n'
        '                keyAlias TB_KEY_ALIAS\n'
        '                keyPassword TB_KEY_PASSWORD\n'
        '            }\n'
        '        }\n'
        '    }\n\n'
        '    buildTypes {\n'
        '        release {\n'
        '            if (TB_KEYSTORE) {\n'
        '                signingConfig signingConfigs.release\n'
        '            }\n'
        '            minifyEnabled false\n'
        '        }\n'
        '    }\n\n'
        '    productFlavors {\n        phone {')

    # The braille keyboard module asks for a permission named after Google package, which a
    # renamed app does not declare. Ask for the app own permission instead.
    sub('braille/brailleime/src/phone/AndroidManifest.xml',
        'com.google.android.marvin.talkback.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION',
        '${applicationId}.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION')

    # The tutorial exit button is matched by a view id that names Google package, which never
    # matches in a renamed app. Build the id from the package this app is installed as.
    sub('talkback/src/main/java/com/google/android/accessibility/talkback/TalkBackExitController.java',
        '  private static final String EXIT_BUTTON_RES_NAME =\n'
        '      "com.google.android.marvin.talkback:id/training_exit_talkback_button";',
        '  /** The tutorial exit button, in the package this app is installed as. */\n'
        '  private String exitButtonResName() {\n'
        '    return service.getPackageName() + ":id/training_exit_talkback_button";\n'
        '  }')

    sub('talkback/src/main/java/com/google/android/accessibility/talkback/TalkBackExitController.java',
        '        targetNode = TextUtils.equals(viewResIdName, EXIT_BUTTON_RES_NAME) ? node : null;',
        '        targetNode = TextUtils.equals(viewResIdName, exitButtonResName()) ? node : null;')

    # With no label the app is listed by its package name in Settings and in the launcher.
    sub('src/main/AndroidManifest.xml',
        '     android:enableOnBackInvokedCallback="true"\n',
        '     android:enableOnBackInvokedCallback="true"\n'
        '     android:label="@string/talkback_title"\n')

    # A direct-boot accessibility service is eligible to be bound before the first unlock. Nothing in
    # this app needs to run that early, and a mishandled early bind is one explanation for a service
    # that never binds, so the service and the label provider give it up.
    sub('talkback/src/main/AndroidManifest.xml',
        '            android:name="com.google.android.marvin.talkback.TalkBackService"\n'
        '            android:exported="true"\n'
        '            android:label="@string/talkback_title"\n'
        '            android:permission="android.permission.BIND_ACCESSIBILITY_SERVICE"\n'
        '            android:settingsActivity="com.android.talkback.TalkBackPreferencesActivity"\n'
        '            android:directBootAware="true">',
        '            android:name="com.google.android.marvin.talkback.TalkBackService"\n'
        '            android:exported="true"\n'
        '            android:label="@string/talkback_title"\n'
        '            android:permission="android.permission.BIND_ACCESSIBILITY_SERVICE"\n'
        '            android:settingsActivity="com.android.talkback.TalkBackPreferencesActivity"\n'
        '            android:directBootAware="false">')

    sub('talkback/src/main/AndroidManifest.xml',
        '            android:name="com.google.android.accessibility.talkback.labeling.LabelProvider"\n'
        '            android:authorities="${applicationId}.providers.LabelProvider"\n'
        '            android:exported="true"\n'
        '            android:directBootAware="true" />',
        '            android:name="com.google.android.accessibility.talkback.labeling.LabelProvider"\n'
        '            android:authorities="${applicationId}.providers.LabelProvider"\n'
        '            android:exported="true"\n'
        '            android:directBootAware="false" />')

    # A braille display over USB is an extra, not a requirement: a required feature hides the app
    # from every device without a USB host controller.
    sub('braille/brailledisplay/src/phone/AndroidManifest.xml',
        '<uses-feature android:name="android.hardware.usb.host" />',
        '<uses-feature android:name="android.hardware.usb.host" android:required="false" />')
