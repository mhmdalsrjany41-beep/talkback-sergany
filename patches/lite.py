"""Shrinks the lite build by keeping Arabic and English resources only.

The APK is assembled by the root module, so that is where the packaging rule goes. The resource
table carries about eighty languages and is most of the APK size; keeping Arabic and English takes
it from 27 MB to under 2 MB, which is what brings the build under the size a chat app will carry.

Every native library stays. The braille libraries are loaded from static initialisers in
BrlttyEncoder and LouisTranslation, which are reached when a braille display is used rather than at
service startup, so their absence is not expected to matter. They stay anyway: r45 dropped them and
r46 kept them and both failed to start, and a build should not carry a difference nobody measured.

x86_64 is packed as well, so the emulator test can run the shipped APK on a Linux runner.
"""

import pathlib

BUILD_GRADLE = pathlib.Path('src/build.gradle')

LITE = '''
// Lite build: Arabic and English resources only, every native library kept.
android {
    defaultConfig {
        resourceConfigurations += ['ar', 'en']
        ndk {
            abiFilters 'arm64-v8a', 'armeabi-v7a', 'x86_64'
        }
    }
}
'''

text = BUILD_GRADLE.read_text(encoding='utf-8')
assert 'resourceConfigurations' not in text, 'lite packaging already applied'
BUILD_GRADLE.write_text(text.rstrip('\n') + '\n' + LITE, encoding='utf-8')
print('lite packaging applied to %s' % BUILD_GRADLE)
