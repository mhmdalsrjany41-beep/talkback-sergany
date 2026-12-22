"""Strips the braille native libraries and the unused translations for the lite build.

The APK is assembled by the root module, so that is where the packaging rules go.

The lite APK is the same app without braille: libbrlttywrap, liblouis and liblouiswrap are not
packaged, and the resource table keeps Arabic and English only, which is most of its size. It runs
after the full build, so one run publishes both.
"""

import pathlib

BUILD_GRADLE = pathlib.Path('src/build.gradle')

LITE = '''
// Lite build: no braille native libraries, Arabic and English only.
android {
    packaging {
        jniLibs {
            excludes += ['**/libbrlttywrap.so', '**/liblouis.so', '**/liblouiswrap.so']
        }
    }
    defaultConfig {
        resourceConfigurations += ['ar', 'en']
    }
}
'''

text = BUILD_GRADLE.read_text(encoding='utf-8')
assert 'libbrlttywrap.so' not in text, 'lite packaging already applied'
BUILD_GRADLE.write_text(text.rstrip('\n') + '\n' + LITE, encoding='utf-8')
print('lite packaging applied to %s' % BUILD_GRADLE)
