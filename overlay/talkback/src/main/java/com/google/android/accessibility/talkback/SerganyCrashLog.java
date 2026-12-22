package com.google.android.accessibility.talkback;

import android.content.Context;
import android.os.Build;
import android.os.Process;
import android.os.SystemClock;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * Records the last uncaught exception, and every time the accessibility service was created or
 * connected, in the app own storage, so a phone that will not show a crash can still be asked what
 * happened.
 */
public final class SerganyCrashLog {

  private static final String CRASH_FILE = "sergany-crash.txt";
  private static final String SERVICE_FILE = "sergany-service.txt";

  private SerganyCrashLog() {}

  /** Installs the recorder, before anything else in the process runs. */
  public static void install(Context context) {
    final Context app = context.getApplicationContext();
    final Thread.UncaughtExceptionHandler previous = Thread.getDefaultUncaughtExceptionHandler();
    Thread.setDefaultUncaughtExceptionHandler(
        (thread, throwable) -> {
          record(app, throwable);
          if (previous != null) {
            previous.uncaughtException(thread, throwable);
          }
        });
  }

  private static void record(Context context, Throwable throwable) {
    StringWriter trace = new StringWriter();
    throwable.printStackTrace(new PrintWriter(trace));
    String text =
        "Android API " + Build.VERSION.SDK_INT + " at " + stamp() + System.lineSeparator() + trace;
    write(context, CRASH_FILE, text, false);
  }

  /**
   * Appends one line to the service breadcrumb. It lives beside the crash file rather than inside
   * it, because the crash file is rewritten on every crash and cleared from the screen.
   */
  public static void noteServiceEvent(Context context, String what) {
    String line =
        stamp()
            + " uptime="
            + SystemClock.uptimeMillis()
            + " pid="
            + Process.myPid()
            + ' '
            + what
            + System.lineSeparator();
    write(context.getApplicationContext(), SERVICE_FILE, line, true);
  }

  private static void write(Context context, String name, String text, boolean append) {
    try {
      FileWriter writer = new FileWriter(new File(context.getFilesDir(), name), append);
      try {
        writer.write(text);
      } finally {
        writer.close();
      }
    } catch (Exception ignored) {
      // Recording must never replace the event it is recording.
    }
  }

  /** Returns the last recorded crash, or an empty string when there is none. */
  public static String read(Context context) {
    return readFile(context, CRASH_FILE);
  }

  /** Returns the service breadcrumb, oldest line first, or an empty string when there is none. */
  public static String readServiceEvents(Context context) {
    return readFile(context, SERVICE_FILE);
  }

  private static String readFile(Context context, String name) {
    try {
      File file = new File(context.getFilesDir(), name);
      if (!file.exists()) {
        return "";
      }
      byte[] data = new byte[(int) file.length()];
      FileInputStream stream = new FileInputStream(file);
      try {
        int read = 0;
        while (read < data.length) {
          int count = stream.read(data, read, data.length - read);
          if (count < 0) {
            break;
          }
          read += count;
        }
      } finally {
        stream.close();
      }
      return new String(data, "UTF-8");
    } catch (Exception e) {
      return "";
    }
  }

  /** Removes the recorded crash. The breadcrumb is kept, because it is the history of the service. */
  public static void clear(Context context) {
    new File(context.getFilesDir(), CRASH_FILE).delete();
  }

  private static String stamp() {
    return new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(new Date());
  }
}
