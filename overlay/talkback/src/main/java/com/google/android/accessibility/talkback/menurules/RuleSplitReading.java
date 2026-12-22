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

import android.content.Context;
import android.content.SharedPreferences;
import android.text.TextUtils;
import android.view.Menu;
import android.view.MenuItem;
import androidx.core.view.accessibility.AccessibilityNodeInfoCompat;
import com.google.android.accessibility.talkback.Feedback;
import com.google.android.accessibility.talkback.Pipeline;
import com.google.android.accessibility.talkback.R;
import com.google.android.accessibility.talkback.contextmenu.ContextMenu;
import com.google.android.accessibility.talkback.contextmenu.ContextMenuItem;
import com.google.android.accessibility.talkback.contextmenu.OnContextMenuItemClickListener;
import com.google.android.accessibility.utils.AccessibilityNodeInfoUtils;
import com.google.android.accessibility.utils.SharedPreferencesUtils;
import com.google.android.accessibility.utils.output.SpeechController;
import com.google.android.accessibility.utils.output.SpeechController.SpeakOptions;
import java.text.BreakIterator;
import java.util.ArrayList;
import java.util.List;

/**
 * Split reading: the focused text cut into pieces, one menu item per piece, by paragraph,
 * sentence, word or character.
 *
 * <p>The text is split when the menu opens, and a piece is spoken only when its item is activated.
 */
public class RuleSplitReading extends NodeMenuRule {

  /** How the text is cut. The stored preference holds one of these values. */
  private static final int MODE_PARAGRAPH = 0;

  private static final int MODE_SENTENCE = 1;
  private static final int MODE_WORD = 2;
  private static final int MODE_CHARACTER = 3;

  private static final int[] MODE_LABELS = {
    R.string.sergany_split_by_paragraph,
    R.string.sergany_split_by_sentence,
    R.string.sergany_split_by_word,
    R.string.sergany_split_by_character,
  };

  /** Item ids: the four mode items first, then one item per piece. */
  private static final int ITEM_ID_MODE_BASE = 100;

  private static final int ITEM_ID_PIECE_BASE = 1000;

  /** A very long node would build a very long menu; this keeps the menu usable. */
  private static final int MAX_PIECES = 200;

  private final Pipeline.FeedbackReturner pipeline;

  public RuleSplitReading(Pipeline.FeedbackReturner pipeline) {
    super(R.string.pref_sergany_split_reading_key, R.bool.pref_sergany_split_reading_default);
    this.pipeline = pipeline;
  }

  @Override
  public boolean accept(Context context, AccessibilityNodeInfoCompat node) {
    return !TextUtils.isEmpty(getFocusText(node, /* includeAncestors= */ false));
  }

  @Override
  public List<ContextMenuItem> getMenuItemsForNode(
      Context context, AccessibilityNodeInfoCompat node, boolean includeAncestors) {
    List<ContextMenuItem> items = new ArrayList<>();
    String text = getFocusText(node, includeAncestors);
    if (TextUtils.isEmpty(text)) {
      return items;
    }

    int mode = getMode(context);
    for (int i = 0; i < MODE_LABELS.length; i++) {
      ContextMenuItem item =
          ContextMenu.createMenuItem(
              context, Menu.NONE, ITEM_ID_MODE_BASE + i, i, context.getString(MODE_LABELS[i]));
      item.setCheckable(true);
      item.setChecked(i == mode);
      item.setSkipRefocusEvents(true);
      item.setSkipWindowEvents(true);
      item.setOnMenuItemClickListener(new ModeClickListener(context, pipeline, i));
      items.add(item);
    }

    List<String> pieces = split(text, mode);
    for (int i = 0; i < pieces.size(); i++) {
      String piece = pieces.get(i);
      ContextMenuItem item =
          ContextMenu.createMenuItem(
              context,
              Menu.NONE,
              ITEM_ID_PIECE_BASE + i,
              ITEM_ID_MODE_BASE + MODE_LABELS.length + i,
              piece);
      // Stay open: the next swipe is the next piece.
      item.setKeepMenuOpen(true);
      item.setOnMenuItemClickListener(new SpeakClickListener(pipeline, piece));
      items.add(item);
    }
    return items;
  }

  @Override
  public CharSequence getUserFriendlyMenuName(Context context) {
    return context.getString(R.string.title_sergany_split_reading);
  }

  /**
   * The focused text, or the empty string. With ancestors allowed, a node without text of its own
   * is read from the nearest ancestor that has some.
   */
  private static String getFocusText(AccessibilityNodeInfoCompat node, boolean includeAncestors) {
    AccessibilityNodeInfoCompat current = node;
    while (current != null) {
      CharSequence text = AccessibilityNodeInfoUtils.getNodeText(current);
      if (text != null && text.toString().trim().length() > 0) {
        return text.toString().trim();
      }
      current = includeAncestors ? current.getParent() : null;
    }
    return "";
  }

  private static int getMode(Context context) {
    SharedPreferences prefs = SharedPreferencesUtils.getSharedPreferences(context);
    int mode =
        prefs.getInt(context.getString(R.string.pref_sergany_split_mode_key), MODE_SENTENCE);
    return (mode >= 0 && mode < MODE_LABELS.length) ? mode : MODE_SENTENCE;
  }

  private static List<String> split(String text, int mode) {
    switch (mode) {
      case MODE_PARAGRAPH:
        return splitParagraphs(text);
      case MODE_WORD:
        return splitByBreaks(text, BreakIterator.getWordInstance(), /* wordsOnly= */ true);
      case MODE_CHARACTER:
        return splitByBreaks(text, BreakIterator.getCharacterInstance(), /* wordsOnly= */ false);
      case MODE_SENTENCE:
      default:
        return splitSentences(text);
    }
  }

  private static List<String> splitParagraphs(String text) {
    List<String> pieces = new ArrayList<>();
    for (String paragraph : text.split("[\\r\\n]+")) {
      String piece = paragraph.trim();
      if (piece.isEmpty()) {
        continue;
      }
      pieces.add(piece);
      if (pieces.size() >= MAX_PIECES) {
        break;
      }
    }
    return pieces;
  }

  /** Cuts at word or character boundaries, dropping the tokens that carry no letter or digit. */
  private static List<String> splitByBreaks(String text, BreakIterator iterator, boolean wordsOnly) {
    List<String> pieces = new ArrayList<>();
    iterator.setText(text);
    int start = iterator.first();
    for (int end = iterator.next(); end != BreakIterator.DONE; start = end, end = iterator.next()) {
      String piece = text.substring(start, end).trim();
      if (piece.isEmpty()) {
        continue;
      }
      if (wordsOnly && !hasLetterOrDigit(piece)) {
        continue;
      }
      pieces.add(piece);
      if (pieces.size() >= MAX_PIECES) {
        break;
      }
    }
    return pieces;
  }

  private static List<String> splitSentences(String text) {
    List<String> pieces = new ArrayList<>();
    StringBuilder current = new StringBuilder();
    for (int i = 0; i < text.length(); i++) {
      char c = text.charAt(i);
      if (c == '\n' || c == '\r') {
        addPiece(pieces, current);
        continue;
      }
      current.append(c);
      if (isSentenceEnd(c)) {
        while (i + 1 < text.length() && isClosingMark(text.charAt(i + 1))) {
          current.append(text.charAt(++i));
        }
        addPiece(pieces, current);
      }
      if (pieces.size() >= MAX_PIECES) {
        break;
      }
    }
    addPiece(pieces, current);
    return pieces;
  }

  private static void addPiece(List<String> pieces, StringBuilder current) {
    String piece = current.toString().trim();
    current.setLength(0);
    if (!piece.isEmpty() && pieces.size() < MAX_PIECES) {
      pieces.add(piece);
    }
  }

  private static boolean isSentenceEnd(char c) {
    switch (c) {
      case '.':
      case '!':
      case '?':
      case '\u061F': // Arabic question mark
      case '\u06D4': // Arabic full stop
      case '\u3002': // ideographic full stop
      case '\uFF01': // fullwidth exclamation mark
      case '\uFF1F': // fullwidth question mark
      case '\u2026': // ellipsis
        return true;
      default:
        return false;
    }
  }

  private static boolean isClosingMark(char c) {
    switch (c) {
      case '"':
      case '\'':
      case ')':
      case ']':
      case '\u00BB': // right guillemet
      case '\u201D': // right double quote
      case '\u2019': // right single quote
        return true;
      default:
        return false;
    }
  }

  private static boolean hasLetterOrDigit(String piece) {
    for (int i = 0; i < piece.length(); i++) {
      if (Character.isLetterOrDigit(piece.charAt(i))) {
        return true;
      }
    }
    return false;
  }

  private static SpeakOptions speakOptions() {
    return SpeakOptions.create()
        .setQueueMode(SpeechController.QUEUE_MODE_INTERRUPT_AND_UNINTERRUPTIBLE_BY_NEW_SPEECH);
  }

  /** Speaks one piece of the text. */
  private static class SpeakClickListener implements OnContextMenuItemClickListener {
    private final Pipeline.FeedbackReturner pipeline;
    private final String piece;

    SpeakClickListener(Pipeline.FeedbackReturner pipeline, String piece) {
      this.pipeline = pipeline;
      this.piece = piece;
    }

    @Override
    public boolean onMenuItemClick(MenuItem item) {
      return pipeline.returnFeedback(EVENT_ID_UNTRACKED, Feedback.speech(piece, speakOptions()));
    }
  }

  /** Switches how the text is cut, and says which way it now cuts. */
  private static class ModeClickListener implements OnContextMenuItemClickListener {
    private final Context context;
    private final Pipeline.FeedbackReturner pipeline;
    private final int mode;

    ModeClickListener(Context context, Pipeline.FeedbackReturner pipeline, int mode) {
      this.context = context;
      this.pipeline = pipeline;
      this.mode = mode;
    }

    @Override
    public boolean onMenuItemClick(MenuItem item) {
      SharedPreferencesUtils.getSharedPreferences(context)
          .edit()
          .putInt(context.getString(R.string.pref_sergany_split_mode_key), mode)
          .apply();
      CharSequence message =
          context.getString(R.string.sergany_split_mode_set, context.getString(MODE_LABELS[mode]))
              + " "
              + context.getString(R.string.sergany_split_mode_hint);
      return pipeline.returnFeedback(EVENT_ID_UNTRACKED, Feedback.speech(message, speakOptions()));
    }
  }
}
