package com.google.android.accessibility.talkback;

import android.content.Context;
import android.os.Build;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/**
 * Records the last uncaught exception in the app own storage, so a phone that will not show a crash
 * can still be asked what happened.
 */
public final class SerganyCrashLog {

  private static final String FILE_NAME = "sergany-crash.txt";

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
    String stamp = new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(new Date());
    String text =
        "Android API " + Build.VERSION.SDK_INT + " at " + stamp + System.lineSeparator() + trace;
    try {
      FileWriter writer = new FileWriter(new File(context.getFilesDir(), FILE_NAME), false);
      try {
        writer.write(text);
      } finally {
        writer.close();
      }
    } catch (Exception ignored) {
      // Recording must never replace the crash it is recording.
    }
  }

  /** Returns the last recorded crash, or an empty string when there is none. */
  public static String read(Context context) {
    try {
      File file = new File(context.getFilesDir(), FILE_NAME);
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

  /** Removes the recorded crash. */
  public static void clear(Context context) {
    new File(context.getFilesDir(), FILE_NAME).delete();
  }
}
