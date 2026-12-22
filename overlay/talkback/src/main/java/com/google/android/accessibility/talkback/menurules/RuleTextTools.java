/*
 * Copyright (C) 2026 The Sergany fork of TalkBack
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *      http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

package com.google.android.accessibility.talkback.menurules;

import static com.google.android.accessibility.utils.Performance.EVENT_ID_UNTRACKED;

import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.text.TextUtils;
import android.view.Menu;
import android.view.MenuItem;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.inputmethod.InputMethodManager;
import androidx.core.view.accessibility.AccessibilityNodeInfoCompat;
import com.google.android.accessibility.talkback.Feedback;
import com.google.android.accessibility.talkback.Pipeline;
import com.google.android.accessibility.talkback.R;
import com.google.android.accessibility.talkback.contextmenu.ContextMenu;
import com.google.android.accessibility.talkback.contextmenu.ContextMenuItem;
import com.google.android.accessibility.talkback.contextmenu.OnContextMenuItemClickListener;
import com.google.android.accessibility.talkback.utils.ClipboardUtils;
import com.google.android.accessibility.utils.AccessibilityNodeInfoUtils;
import com.google.android.accessibility.utils.SharedPreferencesUtils;
import com.google.android.accessibility.utils.output.SpeechController;
import com.google.android.accessibility.utils.output.SpeechController.SpeakOptions;
import java.util.ArrayList;
import java.util.List;

/**
 * Text tools for the focused item: clear, copy, append to the clipboard, favourites, keyboard
 * choice, and the links and numbers on screen.
 *
 * <p>The stores hold what this build copied and what the user kept, not a system-wide clipboard
 * history. Nothing is read or written until an entry is activated.
 */
public class RuleTextTools extends NodeMenuRule {

  private static final int ITEM_ID_CLEAR = 200;
  private static final int ITEM_ID_COPY = 201;
  private static final int ITEM_ID_APPEND = 202;
  private static final int ITEM_ID_SAVE = 203;
  private static final int ITEM_ID_KEYBOARD = 204;
  private static final int ITEM_ID_HISTORY_BASE = 300;
  private static final int ITEM_ID_FAVOURITE_BASE = 400;
  private static final int ITEM_ID_LINK_BASE = 500;

  /** Stored texts kept, and how many the menu offers. */
  private static final int STORE_MAX = 12;

  private static final int STORE_SHOWN = 6;
  private static final int LINKS_SHOWN = 15;
  private static final String SEPARATOR = "\u0001";

  private final Pipeline.FeedbackReturner pipeline;

  public RuleTextTools(Pipeline.FeedbackReturner pipeline) {
    super(R.string.pref_sergany_tools_key, R.bool.pref_sergany_tools_default);
    this.pipeline = pipeline;
  }

  @Override
  public boolean accept(Context context, AccessibilityNodeInfoCompat node) {
    return node != null;
  }

  @Override
  public List<ContextMenuItem> getMenuItemsForNode(
      Context context, AccessibilityNodeInfoCompat node, boolean includeAncestors) {
    List<ContextMenuItem> items = new ArrayList<>();
    if (node == null) {
      return items;
    }
    String text = nodeText(node);

    items.add(
        item(
            context,
            ITEM_ID_CLEAR,
            0,
            context.getString(R.string.sergany_tools_clear),
            new ClearClickListener(context, pipeline, node)));
    items.add(
        item(
            context,
            ITEM_ID_COPY,
            1,
            context.getString(R.string.sergany_tools_copy),
            new StoreClickListener(context, pipeline, text, Store.HISTORY, R.string.sergany_tools_copied)));
    items.add(
        item(
            context,
            ITEM_ID_APPEND,
            2,
            context.getString(R.string.sergany_tools_append),
            new AppendClickListener(context, pipeline, text)));
    items.add(
        item(
            context,
            ITEM_ID_SAVE,
            3,
            context.getString(R.string.sergany_tools_save),
            new StoreClickListener(
                context, pipeline, text, Store.FAVOURITES, R.string.sergany_tools_saved)));
    items.add(
        item(
            context,
            ITEM_ID_KEYBOARD,
            4,
            context.getString(R.string.sergany_tools_keyboard),
            new KeyboardClickListener(context, pipeline)));

    // What this build copied before, newest first.
    List<String> history = Store.load(context, Store.HISTORY);
    for (int i = 0; i < Math.min(history.size(), STORE_SHOWN); i++) {
      String entry = history.get(i);
      items.add(
          item(
              context,
              ITEM_ID_HISTORY_BASE + i,
              10 + i,
              context.getString(R.string.sergany_tools_history_prefix, preview(entry)),
              new CopyEntryClickListener(context, pipeline, entry)));
    }

    List<String> favourites = Store.load(context, Store.FAVOURITES);
    for (int i = 0; i < Math.min(favourites.size(), STORE_SHOWN); i++) {
      String entry = favourites.get(i);
      items.add(
          item(
              context,
              ITEM_ID_FAVOURITE_BASE + i,
              20 + i,
              context.getString(R.string.sergany_tools_favourite_prefix, preview(entry)),
              new CopyEntryClickListener(context, pipeline, entry)));
    }

    // Reachable items on this screen: links, numbers, anything clickable.
    List<AccessibilityNodeInfoCompat> nodes = new ArrayList<>();
    collect(rootOf(node), nodes, 0);
    int added = 0;
    for (AccessibilityNodeInfoCompat candidate : nodes) {
      if (added >= LINKS_SHOWN) {
        break;
      }
      String candidateText = nodeText(candidate);
      if (TextUtils.isEmpty(candidateText) || candidateText.length() > 120) {
        continue;
      }
      boolean isLink = candidate.isClickable() || looksLikeNumber(candidateText);
      if (!isLink) {
        continue;
      }
      int labelRes =
          looksLikeNumber(candidateText)
              ? R.string.sergany_tools_number_prefix
              : R.string.sergany_tools_link_prefix;
      items.add(
          item(
              context,
              ITEM_ID_LINK_BASE + added,
              40 + added,
              context.getString(labelRes, candidateText),
              new FocusClickListener(pipeline, candidate)));
      added++;
    }

    return items;
  }

  @Override
  public CharSequence getUserFriendlyMenuName(Context context) {
    return context.getString(R.string.title_sergany_tools);
  }

  private static ContextMenuItem item(
      Context context, int id, int order, CharSequence title, OnContextMenuItemClickListener listener) {
    ContextMenuItem menuItem = ContextMenu.createMenuItem(context, Menu.NONE, id, order, title);
    menuItem.setSkipRefocusEvents(true);
    menuItem.setSkipWindowEvents(true);
    menuItem.setOnMenuItemClickListener(listener);
    return menuItem;
  }

  private static String nodeText(AccessibilityNodeInfoCompat node) {
    CharSequence text = AccessibilityNodeInfoUtils.getNodeText(node);
    return text == null ? "" : text.toString().trim();
  }

  /** A short version of a stored text, for a menu item that gets read out. */
  private static String preview(String text) {
    String flat = text.replace('\n', ' ').trim();
    return flat.length() <= 60 ? flat : flat.substring(0, 60) + "\u2026";
  }

  private static AccessibilityNodeInfoCompat rootOf(AccessibilityNodeInfoCompat node) {
    AccessibilityNodeInfoCompat current = node;
    AccessibilityNodeInfoCompat parent = current.getParent();
    int guard = 0;
    while (parent != null && guard < 60) {
      current = parent;
      parent = current.getParent();
      guard++;
    }
    return current;
  }

  private static void collect(
      AccessibilityNodeInfoCompat node, List<AccessibilityNodeInfoCompat> out, int depth) {
    if (node == null || depth > 40 || out.size() >= 200) {
      return;
    }
    out.add(node);
    for (int i = 0; i < node.getChildCount(); i++) {
      collect(node.getChild(i), out, depth + 1);
    }
  }

  private static boolean looksLikeNumber(String text) {
    int digits = 0;
    for (int i = 0; i < text.length(); i++) {
      char c = text.charAt(i);
      if (Character.isDigit(c)) {
        digits++;
      } else if (c != '+' && c != '-' && c != ' ' && c != '(' && c != ')') {
        return false;
      }
    }
    return digits >= 5;
  }

  private static SpeakOptions speakOptions() {
    return SpeakOptions.create()
        .setQueueMode(SpeechController.QUEUE_MODE_INTERRUPT_AND_UNINTERRUPTIBLE_BY_NEW_SPEECH);
  }

  private static void say(Context context, Pipeline.FeedbackReturner pipeline, int resId) {
    pipeline.returnFeedback(
        EVENT_ID_UNTRACKED, Feedback.speech(context.getString(resId), speakOptions()));
  }

  private static void say(
      Context context, Pipeline.FeedbackReturner pipeline, CharSequence text) {
    pipeline.returnFeedback(EVENT_ID_UNTRACKED, Feedback.speech(text, speakOptions()));
  }

  /** What this build copied, and what the user chose to keep. */
  private enum Store {
    HISTORY(R.string.pref_sergany_tools_history_key),
    FAVOURITES(R.string.pref_sergany_tools_favourites_key);

    final int keyResId;

    Store(int keyResId) {
      this.keyResId = keyResId;
    }

    static List<String> load(Context context, Store store) {
      SharedPreferences prefs = SharedPreferencesUtils.getSharedPreferences(context);
      String stored = prefs.getString(context.getString(store.keyResId), "");
      List<String> entries = new ArrayList<>();
      if (TextUtils.isEmpty(stored)) {
        return entries;
      }
      for (String entry : stored.split(SEPARATOR)) {
        if (!TextUtils.isEmpty(entry.trim())) {
          entries.add(entry);
        }
      }
      return entries;
    }

    static void add(Context context, Store store, String text) {
      if (TextUtils.isEmpty(text)) {
        return;
      }
      List<String> entries = load(context, store);
      entries.remove(text);
      entries.add(0, text);
      while (entries.size() > STORE_MAX) {
        entries.remove(entries.size() - 1);
      }
      SharedPreferencesUtils.getSharedPreferences(context)
          .edit()
          .putString(context.getString(store.keyResId), TextUtils.join(SEPARATOR, entries))
          .apply();
    }
  }

  /** Clears the focused field. */
  private static class ClearClickListener implements OnContextMenuItemClickListener {
    private final Context context;
    private final Pipeline.FeedbackReturner pipeline;
    private final AccessibilityNodeInfoCompat node;

    ClearClickListener(
        Context context, Pipeline.FeedbackReturner pipeline, AccessibilityNodeInfoCompat node) {
      this.context = context;
      this.pipeline = pipeline;
      this.node = node;
    }

    @Override
    public boolean onMenuItemClick(MenuItem item) {
      if (!node.isEditable()) {
        say(context, pipeline, R.string.sergany_tools_not_a_field);
        return true;
      }
      Bundle arguments = new Bundle();
      arguments.putCharSequence(
          AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, "");
      boolean cleared = node.performAction(AccessibilityNodeInfoCompat.ACTION_SET_TEXT, arguments);
      say(
          context,
          pipeline,
          context.getString(
              cleared ? R.string.sergany_tools_cleared : R.string.sergany_tools_clear_failed));
      return true;
    }
  }

  /** Copies the focused text and remembers it. */
  private static class StoreClickListener implements OnContextMenuItemClickListener {
    private final Context context;
    private final Pipeline.FeedbackReturner pipeline;
    private final String text;
    private final Store store;
    private final int confirmationResId;

    StoreClickListener(
        Context context,
        Pipeline.FeedbackReturner pipeline,
        String text,
        Store store,
        int confirmationResId) {
      this.context = context;
      this.pipeline = pipeline;
      this.text = text;
      this.store = store;
      this.confirmationResId = confirmationResId;
    }

    @Override
    public boolean onMenuItemClick(MenuItem item) {
      if (TextUtils.isEmpty(text)) {
        say(context, pipeline, R.string.sergany_tools_no_text);
        return true;
      }
      boolean copied = ClipboardUtils.copyToClipboard(context, text);
      if (copied) {
        Store.add(context, store, text);
      }
      say(
          context,
          pipeline,
          context.getString(copied ? confirmationResId : R.string.sergany_tools_copy_failed));
      return true;
    }
  }

  /** Appends the focused text to what is already on the clipboard. */
  private static class AppendClickListener implements OnContextMenuItemClickListener {
    private final Context context;
    private final Pipeline.FeedbackReturner pipeline;
    private final String text;

    AppendClickListener(Context context, Pipeline.FeedbackReturner pipeline, String text) {
      this.context = context;
      this.pipeline = pipeline;
      this.text = text;
    }

    @Override
    public boolean onMenuItemClick(MenuItem item) {
      if (TextUtils.isEmpty(text)) {
        say(context, pipeline, R.string.sergany_tools_no_text);
        return true;
      }
      CharSequence existing = readClipboard(context);
      if (existing == null) {
        say(context, pipeline, R.string.sergany_tools_clipboard_unreadable);
        return true;
      }
      String joined =
          existing.length() == 0 ? text : existing.toString() + "\n" + text;
      boolean copied = ClipboardUtils.copyToClipboard(context, joined);
      if (copied) {
        Store.add(context, Store.HISTORY, joined);
      }
      say(
          context,
          pipeline,
          context.getString(copied ? R.string.sergany_tools_appended : R.string.sergany_tools_copy_failed));
      return true;
    }
  }

  /** Reads the clipboard, or returns null when the phone does not allow it. */
  private static CharSequence readClipboard(Context context) {
    try {
      ClipboardManager clipboard =
          (ClipboardManager) context.getSystemService(Context.CLIPBOARD_SERVICE);
      if (clipboard == null || !clipboard.hasPrimaryClip()) {
        return "";
      }
      ClipData clip = clipboard.getPrimaryClip();
      if (clip == null || clip.getItemCount() == 0) {
        return "";
      }
      CharSequence text = clip.getItemAt(0).coerceToText(context);
      return text == null ? "" : text;
    } catch (RuntimeException error) {
      return null;
    }
  }

  /** Puts a stored text back on the clipboard. */
  private static class CopyEntryClickListener implements OnContextMenuItemClickListener {
    private final Context context;
    private final Pipeline.FeedbackReturner pipeline;
    private final String entry;

    CopyEntryClickListener(Context context, Pipeline.FeedbackReturner pipeline, String entry) {
      this.context = context;
      this.pipeline = pipeline;
      this.entry = entry;
    }

    @Override
    public boolean onMenuItemClick(MenuItem item) {
      boolean copied = ClipboardUtils.copyToClipboard(context, entry);
      Store.add(context, Store.HISTORY, entry);
      say(
          context,
          pipeline,
          context.getString(copied ? R.string.sergany_tools_copied : R.string.sergany_tools_copy_failed));
      return true;
    }
  }

  /** Android's own keyboard picker. */
  private static class KeyboardClickListener implements OnContextMenuItemClickListener {
    private final Context context;
    private final Pipeline.FeedbackReturner pipeline;

    KeyboardClickListener(Context context, Pipeline.FeedbackReturner pipeline) {
      this.context = context;
      this.pipeline = pipeline;
    }

    @Override
    public boolean onMenuItemClick(MenuItem item) {
      InputMethodManager inputMethodManager =
          (InputMethodManager) context.getSystemService(Context.INPUT_METHOD_SERVICE);
      if (inputMethodManager == null) {
        say(context, pipeline, R.string.sergany_tools_keyboard_failed);
        return true;
      }
      say(context, pipeline, R.string.sergany_tools_keyboard_opening);
      inputMethodManager.showInputMethodPicker();
      return true;
    }
  }

  /** Moves the reading focus to an item on the screen. */
  private static class FocusClickListener implements OnContextMenuItemClickListener {
    private final Pipeline.FeedbackReturner pipeline;
    private final AccessibilityNodeInfoCompat target;

    FocusClickListener(Pipeline.FeedbackReturner pipeline, AccessibilityNodeInfoCompat target) {
      this.pipeline = pipeline;
      this.target = target;
    }

    @Override
    public boolean onMenuItemClick(MenuItem item) {
      target.performAction(AccessibilityNodeInfoCompat.ACTION_ACCESSIBILITY_FOCUS);
      return true;
    }
  }
}
