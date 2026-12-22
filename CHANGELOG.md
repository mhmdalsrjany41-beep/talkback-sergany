# Changelog

One line per change, newest first, with the reason it was made. A change that is a hypothesis gets
its hypothesis written down before the build, and the build number that proved or disproved it.

## Where this stopped, 22 December 2026

The screen reader is parked at his request: leave it until he has an Android 15 phone again. What
follows is what the next person needs before picking it up.

- The fork installs and its launcher screen runs, and the accessibility service never binds on his
  OPPO A16K, Android 11, API 30. The service is installed, exported, guarded by
  BIND_ACCESSIBILITY_SERVICE, not disabled, and both accessibility app-ops read MODE_ALLOWED, so the
  system is not refusing it. The process dies at the moment the service would be created, with
  REASON_CRASH and, at the time, no trace.
- The recorder could not write a crash: install() captured getApplicationContext() inside
  attachBaseContext, where it is null on API 30, so the first crash threw inside the handler. Fixed
  on branch service-report; the crash file now appends and numbers each crash, and the handler
  cannot throw.
- stock-r10 carries the instrument: the fixed recorder, a static-initialiser breadcrumb in
  TalkBackService, the system's exit reasons with their description and trace, the two app-ops, and
  whether Google's TalkBack is a system app here. It has not been sent to him.
- The same 16.2 base ran on his previous Android 15 phone, and Google's TalkBack 17.2 runs on this
  OPPO. So the open question is the 16.2 base on API 30, not the platform and not the rename.
- Two identity defects were fixed in stock-r2 and stock-r4: the braille keyboard permission named
  after Google's package, and the tutorial exit button view id built from it.
- Four defects in the fork's own feature layer are still open: the tools menu walks the whole screen
  when it opens, the rotor switch leaves a dead three-finger gesture, the list-browsing switch gates
  only one of its four edits, and the tools title stays English in an Arabic interface.
- The signing keystore, the stock workflow and the release pipeline are unchanged and working.

## 2026-12-22

- The exit reasons now carry the system's own description and, when the system keeps one, the trace
  it recorded, and the screen says whether Google's TalkBack is a system app on this phone. Reason:
  for a Java crash the system's description names the exception class even when our handler never
  ran, which is the one thing our own recorder cannot tell us; and if Google's TalkBack is
  preinstalled then "it works" says nothing about a sideloaded TalkBack being accepted.
- The recorder could not write a crash, and that is why every reading came back empty. install()
  captured getApplicationContext() inside attachBaseContext, where it is null on API 30, so the
  first real crash threw a NullPointerException inside the handler instead of recording. Fixed: the
  recorder keeps the base context, catches Throwable everywhere and never throws. The crash file now
  appends and numbers each crash, and the screen prints how many times the recorder ran, because
  "no crash recorded" and "no crash happened" must not look the same again.
- TalkBackService writes a breadcrumb from a static initialiser, with no Context at all, so the
  screen can tell a crash during class initialisation from one in onCreate from a service that was
  never reached.
- Two identity defects fixed in patches/packaging.py. The braille keyboard module asked for a
  permission named after Google's package, and the tutorial exit button was matched by a view id
  in Google's package. Both are wrong once the app is renamed, and neither is expected to be the
  startup fault, which is why they are recorded as defects rather than as a fix.
  Hypothesis stated before the build: if a hardcoded old package name is what stops the service,
  these two were the last ones and stock-r2 will start. If stock-r2 still fails, the cause is not
  our identity changes, and the next step is the error text from the phone rather than another
  variant.
- Leading explanation for every failed build, not yet confirmed: his phone is a realme C53 on
  Android 15, and Android 13 and later block an accessibility service for an app installed from a
  file until the user allows restricted settings for it in App info. That would explain why stock
  failed exactly like the feature build. Source: support.google.com/android/answer/12623953.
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
