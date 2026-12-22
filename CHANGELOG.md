# Changelog

One line per change, newest first, with the reason it was made. A change that is a hypothesis gets
its hypothesis written down before the build, and the build number that proved or disproved it.

## 2026-12-22

- Stock bisect build (stock-r1): stock TalkBack with only the packaging edits, Arabic and English
  resources, every native library. Reason: both lite builds failed to start on the phone and we
  could not tell whether the fork features or the packaging were at fault. This build separates
  the two.
- The packaging edits moved into patches/packaging.py, used by both builds. Reason: the stock build
  and the feature build must not drift apart in how they rename or sign the app.
- The lite build keeps every native library and prunes only languages (r46). Reason: r45 removed
  the braille libraries as well; keeping them removes one variable at a time. 40 MB, still under
  the 50 MB a chat app will carry.
- An emulator test workflow, .github/workflows/smoke.yml. Reason: builds were reaching the phone
  with no test at all, and one of them could not start. The test installs an APK, switches the
  accessibility service on, and fails the run if the service does not bind.
- The lite build packs x86_64 as well. Reason: the emulator test runs on a Linux runner, which is
  x86_64, so it cannot test an ARM-only APK.

## Earlier

- r45 lite, 30.8 MB: removed the braille native libraries and every language except Arabic and
  English. This build did not start on the phone. It is the reason for the bisect above.
- r41 to r44: earcons, the tools menu, split reading, the reading-granularity gestures and the
  renames.
- r5 to r14: the first reproducible builds of stock TalkBack with the rename, then the first
  features.

## Rules

- State the hypothesis before changing anything, and record the result against it.
- Review the diff before every build, piece by piece.
- No build goes to the user until it has either started in the emulator test or been proven to
  start on a device.
