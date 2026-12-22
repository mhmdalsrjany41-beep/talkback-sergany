# Changelog

One line per change, newest first, with the reason it was made. A change that is a hypothesis gets
its hypothesis written down before the build, and the build number that proved or disproved it.

## 2026-12-22

- The accessibility service and the label provider are no longer direct boot aware. Hypothesis
  stated before the build: a direct-boot service may be bound before the first unlock, very few
  third-party apps declare it, and if ColorOS 11 mishandles that early bind the service lands in the
  crashed set and never binds again until the switch is toggled, which is what he sees. Nothing in
  this app needs to run before first unlock, so the attribute costs nothing. If run 9 binds and
  speaks, this was it; if it does not, the instrument says where the service died.
- The recorder could not write a crash, and that is why every reading came back empty. install()
  captured getApplicationContext() inside attachBaseContext, where it is null on API 30, so the
  first real crash threw a NullPointerException inside the handler instead of recording. Fixed: the
  recorder keeps the base context, catches Throwable everywhere and never throws. The crash file now
  appends and numbers each crash, and the screen prints how many times the recorder ran, because
  "no crash recorded" and "no crash happened" must not look the same again.
- TalkBackService writes a breadcrumb from a static initialiser, with no Context at all, so the
  screen can tell a crash during class initialisation from one in onCreate from a service that was
  never reached.
- The screen prints the device memory and our own totalPss. Reason: two LOW_MEMORY kills happened
  while he was reading a plain text screen with the service off, and the numbers say whether that is
  the phone or the app.
- The service leaves a breadcrumb, and the screen reads it beside Android's record of why the
  process ended. Reason: he switched the service on, it stayed on, and nothing happened, so from the
  app alone we cannot tell "never created" from "created and died". TalkBackService.onCreate and
  onServiceConnected append one line each, time, uptime, pid and what happened, to a file beside the
  crash file; the screen counts those lines and prints
  ActivityManager.getHistoricalProcessExitReasons with Process.getStartUptimeMillis, so the
  breadcrumb timestamps can be compared against the process that is running now.
- The diagnostic screen now prints what Android thinks of the accessibility service, starting with
  the app-op that decides whether the service may bind at all. Reason: he switched the service on,
  it stayed on, and nothing happened. On Android 11 the system skips an accessibility service whose
  app-op is not allowed and logs nothing the app can see, so the app-op is the first thing to read.
  The screen prints the bind op and the access-accessibility op by their public op strings, wrapped,
  so a platform without the op says so instead of failing. Then the enabled-services string whole,
  accessibility_enabled, the enabled and installed lists, our component as the system has it, our
  running services, and the device.
- The crash recorder is now in the stock build. Reason: stock-r4 was published with no recorder in
  it at all, neither the classes nor the launcher entry. The two source files sat one directory too
  deep for the overlay mapping, so they were copied to a directory nothing compiles, and
  patches/diagnostics.py was called by neither build script.
- patches/diagnostics.py resolves overlay files from overlay/, not overlay/talkback/. Reason: the
  overlay mirrors the tree from the module down, so stripping overlay/talkback/ left the files one
  module too high.
- The application element carries android:label="@string/talkback_title". Reason: with no label,
  Settings and the launcher list the app as com.sergany.talkback.
- The braille display module no longer requires android.hardware.usb.host. Reason: a required
  feature hides the app from any device without a USB host controller.
- Corrected the lite build note about braille. The braille libraries are loaded from static
  initialisers in BrlttyEncoder and LouisTranslation, which run when a braille display is used, not
  during service startup; the earlier note said the service loads them at startup.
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
