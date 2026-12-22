package com.google.android.accessibility.talkback;

import android.app.Activity;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/** Shows the last recorded crash as plain text, so any screen reader can read it aloud. */
public class SerganyCrashActivity extends Activity {

  private static final String NO_CRASH =
      "No crash recorded yet. Turn TalkBack Sergany on in Accessibility settings, then open this"
          + " screen again to read what went wrong.";

  @Override
  protected void onCreate(Bundle savedInstanceState) {
    super.onCreate(savedInstanceState);

    String crash = SerganyCrashLog.read(this);
    if (crash.isEmpty()) {
      crash = NO_CRASH;
    }

    TextView text = new TextView(this);
    text.setText(crash);
    text.setTextIsSelectable(true);
    text.setPadding(48, 48, 48, 48);

    ScrollView scroll = new ScrollView(this);
    scroll.addView(text);

    Button clear = new Button(this);
    clear.setText("Clear this report");
    clear.setOnClickListener(
        view -> {
          SerganyCrashLog.clear(this);
          recreate();
        });

    LinearLayout layout = new LinearLayout(this);
    layout.setOrientation(LinearLayout.VERTICAL);
    layout.addView(
        scroll, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));
    layout.addView(clear);
    setContentView(layout);
  }
}
