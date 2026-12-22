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
 * Records every uncaught exception, and every time the accessibility service was loaded, created or
 * connected, in the app own storage, so a phone that will not show a crash can still be asked what
 * happened.
 *
 * Nothing in here may throw. A recorder that throws replaces the crash it was recording with its own
 * failure, which is what happened while the context was taken from attachBaseContext.
 */
public final class SerganyCrashLog {

  private static final String CRASH_FILE = "sergany-crash.txt";
  private static final String SERVICE_FILE = "sergany-service.txt";

  /**
   * Where the breadcrumb goes when there is no Context yet, as in a static initialiser. The app own
   * data directory, tried in both the forms Android uses.
   */
  private static final String[] DATA_DIRS = {
    "/data/user/0/com.sergany.talkback/files", "/data/data/com.sergany.talkback/files"
  };

  private SerganyCrashLog() {}

  /** Installs the recorder, before anything else in the process runs. */
  public static void install(Context context) {
    try {
      // The context passed to attachBaseContext is the one that works. getApplicationContext()
      // returns null this early, and a null context here breaks the recorder on the first crash.
      final Context app = context;
      final Thread.UncaughtExceptionHandler previous = Thread.getDefaultUncaughtExceptionHandler();
      Thread.setDefaultUncaughtExceptionHandler(
          (thread, throwable) -> {
            try {
              record(app, throwable);
            } catch (Throwable recording) {
              // Recording must never replace the crash it is recording.
            }
            if (previous != null) {
              previous.uncaughtException(thread, throwable);
            }
          });
    } catch (Throwable ignored) {
      // A recorder that cannot install is still better than a process that dies installing it.
    }
  }

  private static void record(Context context, Throwable throwable) {
    StringWriter trace = new StringWriter();
    throwable.printStackTrace(new PrintWriter(trace));
    String text =
        "crash #"
            + (countCrashes(context) + 1)
            + " at "
            + stamp()
            + " pid="
            + Process.myPid()
            + " api="
            + Build.VERSION.SDK_INT
            + System.lineSeparator()
            + trace
            + System.lineSeparator();
    write(context.getFilesDir(), CRASH_FILE, text);
  }

  /** How many times the recorder has written a crash into this app's storage. */
  public static int countCrashes(Context context) {
    String text = readFile(context.getFilesDir(), CRASH_FILE);
    int count = 0;
    for (String line : text.split("\n")) {
      if (line.startsWith("crash #")) {
        count++;
      }
    }
    return count;
  }

  /**
   * Appends one line to the service breadcrumb. It lives beside the crash file rather than inside
   * it, because the crash file is cleared from the screen.
   */
  public static void noteServiceEvent(Context context, String what) {
    try {
      write(context.getFilesDir(), SERVICE_FILE, breadcrumb(what));
    } catch (Throwable ignored) {
      // A breadcrumb must never replace the event it records.
    }
  }

  /**
   * Appends one line to the same breadcrumb with no Context at all, for code that runs before any
   * Context exists, such as a static initialiser.
   */
  public static void noteServiceEventStatic(String what) {
    for (String dir : DATA_DIRS) {
      try {
        write(new File(dir), SERVICE_FILE, breadcrumb(what));
        return;
      } catch (Throwable ignored) {
        // Try the other form of the path.
      }
    }
  }

  private static String breadcrumb(String what) {
    return stamp()
        + " uptime="
        + SystemClock.uptimeMillis()
        + " pid="
        + Process.myPid()
        + ' '
        + what
        + System.lineSeparator();
  }

  private static void write(File dir, String name, String text) {
    FileWriter writer = null;
    try {
      writer = new FileWriter(new File(dir, name), true);
      writer.write(text);
    } catch (Throwable ignored) {
      // Nothing to do: the caller decides whether a failure matters.
    } finally {
      if (writer != null) {
        try {
          writer.close();
        } catch (Throwable ignored) {
          // Closing a file that was never opened.
        }
      }
    }
  }

  /** Returns every recorded crash, oldest first, or an empty string when there is none. */
  public static String read(Context context) {
    return readFile(context.getFilesDir(), CRASH_FILE);
  }

  /** Returns the service breadcrumb, oldest line first, or an empty string when there is none. */
  public static String readServiceEvents(Context context) {
    return readFile(context.getFilesDir(), SERVICE_FILE);
  }

  private static String readFile(File dir, String name) {
    FileInputStream stream = null;
    try {
      File file = new File(dir, name);
      if (!file.exists()) {
        return "";
      }
      byte[] data = new byte[(int) file.length()];
      stream = new FileInputStream(file);
      int read = 0;
      while (read < data.length) {
        int count = stream.read(data, read, data.length - read);
        if (count < 0) {
          break;
        }
        read += count;
      }
      return new String(data, "UTF-8");
    } catch (Throwable e) {
      return "";
    } finally {
      if (stream != null) {
        try {
          stream.close();
        } catch (Throwable ignored) {
          // Reading failed; nothing to close.
        }
      }
    }
  }

  /** Removes the recorded crashes. The breadcrumb is kept, because it is the history of the service. */
  public static void clear(Context context) {
    try {
      new File(context.getFilesDir(), CRASH_FILE).delete();
    } catch (Throwable ignored) {
      // Nothing to do.
    }
  }

  private static String stamp() {
    return new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(new Date());
  }
}
