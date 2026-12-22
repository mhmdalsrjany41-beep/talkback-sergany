"""Build changes for the Sergany fork of TalkBack.

The fork is google/talkback at a pinned commit plus two layers:

  overlay/        files the fork adds, laid out the way they sit in the tree
  this script     edits that have to land inside upstream files

Every edit is an exact replacement with an assertion, so a moved upstream line fails the build
instead of shipping a half-patched tree. Nothing here runs on the device.
"""

import importlib.util
import pathlib
import re

root = pathlib.Path('src')
fork = pathlib.Path(__file__).resolve().parent.parent


def sub(path, old, new):
    p = root / path
    s = p.read_text(encoding='utf-8')
    assert old in s, 'pattern missing in %s: %r' % (path, old[:80])
    p.write_text(s.replace(old, new, 1), encoding='utf-8')


def copy_overlay():
    """Copies the files this fork adds into the upstream tree."""
    source_root = fork / 'overlay' / 'talkback'
    for source in sorted(source_root.rglob('*')):
        if not source.is_file():
            continue
        target = root / source.relative_to(fork / 'overlay')
        assert not target.exists(), 'overlay would replace an upstream file: %s' % target
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source.read_text(encoding='utf-8'), encoding='utf-8')


def append_strings(target, fragment):
    """Adds the fork's strings to an upstream string file, before its closing tag."""
    extra = (fork / 'overlay' / fragment).read_text(encoding='utf-8').strip('\n')
    sub(target, '</resources>', extra + '\n</resources>')



SEARCH_STRATEGY = (
    'talkback/src/main/java/com/google/android/accessibility/talkback/actor/search/'
    'SearchScreenNodeStrategy.java'
)
SEARCH_OVERLAY = (
    'talkback/src/main/java/com/google/android/accessibility/talkback/actor/search/'
    'SearchScreenOverlay.java'
)

# ---------------------------------------------------------------- packaging

sub('shared.gradle',
    'talkbackApplicationId = "com.android.talkback"',
    'talkbackApplicationId = "com.sergany.talkback"')

sub('talkback/src/main/res/values/strings.xml',
    '>TalkBack_TfP<',
    '>TalkBack Sergany<')

sub('gradle.properties',
    'org.gradle.parallel=true',
    'org.gradle.parallel=true\nkotlin.jvm.target.validation.mode=warning')

# Values are computed as plain variables first: a command expression such as
# "versionCode (expr).toInteger()" binds .toInteger() to the void result of the
# setter, which is a Groovy trap and broke the first build attempt.
sub('build.gradle',
    "final BUILD_TIMESTAMP = new Date().format('yyyy_MM_dd_HHmm')",
    "final BUILD_TIMESTAMP = new Date().format('yyyy_MM_dd_HHmm')\n"
    'final TB_VERSION_CODE = (System.getenv("TB_VERSION_CODE") ?: "1").toInteger()\n'
    'final TB_KEYSTORE = System.getenv("TB_KEYSTORE")\n'
    'final TB_KEYSTORE_PASSWORD = System.getenv("TB_KEYSTORE_PASSWORD")\n'
    'final TB_KEY_ALIAS = System.getenv("TB_KEY_ALIAS") ?: "talkback"\n'
    'final TB_KEY_PASSWORD = System.getenv("TB_KEY_PASSWORD")')

sub('build.gradle',
    '        applicationId talkbackApplicationId\n',
    '        applicationId talkbackApplicationId\n'
    '        versionCode TB_VERSION_CODE\n')

sub('build.gradle',
    '    productFlavors {\n        phone {',
    '    signingConfigs {\n'
    '        release {\n'
    '            if (TB_KEYSTORE) {\n'
    '                storeFile file(TB_KEYSTORE)\n'
    '                storePassword TB_KEYSTORE_PASSWORD\n'
    '                keyAlias TB_KEY_ALIAS\n'
    '                keyPassword TB_KEY_PASSWORD\n'
    '            }\n'
    '        }\n'
    '    }\n\n'
    '    buildTypes {\n'
    '        release {\n'
    '            if (TB_KEYSTORE) {\n'
    '                signingConfig signingConfigs.release\n'
    '            }\n'
    '            minifyEnabled false\n'
    '        }\n'
    '    }\n\n'
    '    productFlavors {\n        phone {')


# ------------------------------------------------- feature 1: list browsing
#
# TalkBack's screen-search panel already lists matching items and can filter by
# keyword, but with an empty keyword it shows nothing: with the "all elements"
# chip and no text, performSearch() returns early. Jieshuo's list browsing shows
# the whole page as one list and narrows it as you type, which is the behaviour
# we want. These edits make an empty keyword mean "everything" instead of
# "nothing"; nothing is added to the focus path, the list is built only when the
# panel is opened.

# A strategy entry point that lists every element with text.
sub(SEARCH_STRATEGY,
    '  /** Searches the list for the given {@code listType}, notifies observer of results. */',
    '  /**\n'
    '   * Lists every element with text on the current screen, for list browsing. This is the\n'
    '   * screen-search list with no keyword and no list type, so it shows everything.\n'
    '   */\n'
    '  public void searchAllElements() {\n'
    '    SearchState searchState =\n'
    '        performSearchInternal(null, null, SearchState.SearchType.SEARCH_TYPE_LIST);\n'
    '    if (observer != null) {\n'
    '      observer.updateSearchState(searchState);\n'
    '    }\n'
    '  }\n\n'
    '  /** Searches the list for the given {@code listType}, notifies observer of results. */')

# No keyword and no list type now means every cached node, not an empty result.
sub(SEARCH_STRATEGY,
    '      } else if (listTypeFilter != null) {\n'
    '        @Nullable CharSequence displayText = getDisplayTextForNode(node);',
    '      } else {\n'
    '        @Nullable CharSequence displayText = getDisplayTextForNode(node);')

# An empty keyword with the all-elements chip lists everything.
sub(SEARCH_OVERLAY,
    '      if (searchQuery.isEmpty()) {\n'
    '        // The "all elements" chip is selected, but there\'s no keyword, so don\'t search.\n'
    '        return;\n'
    '      } else {\n'
    '        searchStrategy.searchByKeyword(searchQuery);\n'
    '      }',
    '      if (searchQuery.isEmpty()) {\n'
    '        // List browsing: with no keyword, list every element on the screen.\n'
    '        searchStrategy.searchAllElements();\n'
    '      } else {\n'
    '        searchStrategy.searchByKeyword(searchQuery);\n'
    '      }')

# Opening the panel fills the list immediately instead of showing an empty page.
sub(SEARCH_OVERLAY,
    '    // Search using the existing list type, if present.\n'
    '    if (shouldShowVariousListOnScreenSearch() && selectedListType != null) {\n'
    '      performSearch(SearchState.SearchType.SEARCH_TYPE_LIST);\n'
    '    }\n',
    '    // Search using the existing list type, if present.\n'
    '    if (shouldShowVariousListOnScreenSearch() && selectedListType != null) {\n'
    '      performSearch(SearchState.SearchType.SEARCH_TYPE_LIST);\n'
    '    }\n\n'
    '    // List browsing: with no keyword and no list type, show every element on the screen so\n'
    '    // the page can be scanned as one list and narrowed by typing.\n'
    '    if (selectedListType == null\n'
    '        && TextUtils.isEmpty(searchKeyword)\n'
    '        && SharedPreferencesUtils.getBooleanPref(\n'
    '            SharedPreferencesUtils.getSharedPreferences(service),\n'
    '            service.getResources(),\n'
    '            R.string.pref_sergany_list_browsing_key,\n'
    '            R.bool.pref_sergany_list_browsing_default)) {\n'
    '      performSearch(SearchState.SearchType.SEARCH_TYPE_LIST);\n'
    '    }\n')

# Deleting the keyword returns to the full list instead of an empty one.
sub(SEARCH_OVERLAY,
    '            } else if (shouldShowVariousListOnScreenSearch() && selectedListType != null) {\n'
    '              // When the user clears the search query, if a list chip is selected, perform a search\n'
    '              // for the list type.\n'
    '              performSearch(SearchState.SearchType.SEARCH_TYPE_LIST);\n'
    '            } else {\n'
    '              clearSearchResult();\n'
    '            }',
    '            } else if (shouldShowVariousListOnScreenSearch() && selectedListType != null) {\n'
    '              // When the user clears the search query, if a list chip is selected, perform a search\n'
    '              // for the list type.\n'
    '              performSearch(SearchState.SearchType.SEARCH_TYPE_LIST);\n'
    '            } else {\n'
    '              // List browsing: clearing the keyword returns to the full list.\n'
    '              performSearch(SearchState.SearchType.SEARCH_TYPE_LIST);\n'
    '            }')

# The all-elements chip always shows the full list.
sub(SEARCH_OVERLAY,
    '    String keyword = keywordEditText.getText().toString().trim();\n'
    '    if (keyword.isEmpty()) {\n'
    '      clearSearchResult();\n'
    '    } else {\n'
    '      performSearch(SearchState.SearchType.SEARCH_TYPE_LIST);\n'
    '    }',
    '    // List browsing: the all-elements chip always shows the full list.\n'
    '    performSearch(SearchState.SearchType.SEARCH_TYPE_LIST);')

# The panel is now list browsing, so it should say so where the user meets it:
# the TalkBack menu entry, the gesture list and the search shortcut all read this string.


# ------------------------------------------- settings: the Sergany features section
#
# Every feature we add is listed here with a switch and one spoken line, so the user
# can hear what is in the build and turn anything off. The switches are read by the
# code paths below; none of them defaults to something that runs in the background.

STRINGS = 'talkback/src/main/res/values/strings.xml'


sub('talkback/src/main/res/values/bools.xml',
    '    <bool name="skip_tutorial_in_launching">false</bool>\n</resources>',
    '    <bool name="skip_tutorial_in_launching">false</bool>\n'
    '    <!-- Sergany features, all on by default: none of them runs in the background. -->\n'
    '    <bool name="pref_sergany_list_browsing_default">true</bool>\n'
    '    <bool name="pref_sergany_rotor_default">true</bool>\n'
    '    <bool name="pref_sergany_two_step_default">true</bool>\n'
    '</resources>')

sub('talkback/src/main/res/xml/advanced_preferences.xml',
    '</PreferenceScreen>',
    '  <com.google.android.accessibility.material.preference.AccessibilitySuitePreferenceCategory\n'
    '      android:key="@string/pref_category_sergany_key"\n'
    '      android:title="@string/title_pref_sergany_category">\n'
    '    <com.google.android.accessibility.material.preference.AccessibilitySuiteSwitchPreference\n'
    '        android:defaultValue="@bool/pref_sergany_list_browsing_default"\n'
    '        android:key="@string/pref_sergany_list_browsing_key"\n'
    '        android:summary="@string/summary_pref_sergany_list_browsing"\n'
    '        android:title="@string/title_pref_sergany_list_browsing" />\n'
    '    <com.google.android.accessibility.material.preference.AccessibilitySuiteSwitchPreference\n'
    '        android:defaultValue="@bool/pref_sergany_rotor_default"\n'
    '        android:key="@string/pref_sergany_rotor_key"\n'
    '        android:summary="@string/summary_pref_sergany_rotor"\n'
    '        android:title="@string/title_pref_sergany_rotor" />\n'
    '    <com.google.android.accessibility.material.preference.AccessibilitySuiteSwitchPreference\n'
    '        android:defaultValue="@bool/pref_sergany_two_step_default"\n'
    '        android:key="@string/pref_sergany_two_step_key"\n'
    '        android:summary="@string/summary_pref_sergany_two_step"\n'
    '        android:title="@string/title_pref_sergany_two_step" />\n'
    '  </com.google.android.accessibility.material.preference.AccessibilitySuitePreferenceCategory>\n'
    '</PreferenceScreen>')


# ------------------------------------------------ feature 2: reading granularity rotor
#
# TalkBack already cycles reading granularity, but only from the keyboard and from the
# three-finger selector. These two actions make it a gesture of its own: a three-finger
# swipe left or right now changes what left and right navigation moves by. Nothing is
# computed on the focus path; the action is the same feedback the keyboard shortcut uses.

MAPPING = 'talkback/src/main/java/com/google/android/accessibility/talkback/gesture/GestureShortcutMapping.java'

sub(MAPPING,
    '    NEXT(R.string.shortcut_value_next, R.string.shortcut_next),',
    '    NEXT(R.string.shortcut_value_next, R.string.shortcut_next),\n'
    '    NEXT_GRANULARITY(\n'
    '        R.string.shortcut_value_next_granularity, R.string.shortcut_next_granularity),\n'
    '    PREVIOUS_GRANULARITY(\n'
    '        R.string.shortcut_value_previous_granularity, R.string.shortcut_previous_granularity),')

sub('talkback/src/main/res/values/donottranslate.xml',
    '    <string name="pref_shortcut_3finger_swipe_left_default">@string/shortcut_value_select_previous_setting</string>',
    '    <string name="pref_shortcut_3finger_swipe_left_default">@string/shortcut_value_previous_granularity</string>')

sub('talkback/src/main/res/values/donottranslate.xml',
    '    <string name="pref_shortcut_3finger_swipe_right_default">@string/shortcut_value_select_next_setting</string>',
    '    <string name="pref_shortcut_3finger_swipe_right_default">@string/shortcut_value_next_granularity</string>')

CONTROLLER = 'talkback/src/main/java/com/google/android/accessibility/talkback/gesture/GestureController.java'

# The actions themselves already exist upstream (GestureController handles
# shortcut_value_next_granularity), but they are not offered in the gesture list, so no
# gesture can reach them. Offering them is the whole change here, plus the default
# assignment on the three-finger swipes, plus the switch that turns them off.
sub(CONTROLLER,
    '    } else if (action.equals(service.getString(R.string.shortcut_value_previous_granularity))) {\n'
    '      result = pipeline.returnFeedback(eventId, Feedback.focusDirection(PREVIOUS_GRANULARITY));\n'
    '    } else if (action.equals(service.getString(R.string.shortcut_value_next_granularity))) {\n'
    '      result = pipeline.returnFeedback(eventId, Feedback.focusDirection(NEXT_GRANULARITY));',
    '    } else if (action.equals(service.getString(R.string.shortcut_value_previous_granularity))) {\n'
    '      if (isRotorEnabled()) {\n'
    '        result = pipeline.returnFeedback(eventId, Feedback.focusDirection(PREVIOUS_GRANULARITY));\n'
    '      }\n'
    '    } else if (action.equals(service.getString(R.string.shortcut_value_next_granularity))) {\n'
    '      if (isRotorEnabled()) {\n'
    '        result = pipeline.returnFeedback(eventId, Feedback.focusDirection(NEXT_GRANULARITY));\n'
    '      }')


# ------------------------------------------------ feature 3: two-step gestures
#
# Four pairs of one-finger swipes can be assigned their own action in Settings, Gestures,
# Two-step gestures. A gesture is only held for the pairing delay when a pair that starts
# with it is actually assigned, so an unconfigured build behaves exactly like stock.

sub('talkback/src/main/res/xml/gesture_preferences.xml',
    '</PreferenceScreen>',
    '  <com.google.android.accessibility.material.preference.AccessibilitySuitePreferenceCategory\n'
    '      android:key="@string/pref_category_two_step_shortcuts_key"\n'
    '      android:title="@string/two_step_gestures_title">\n'
    '    <com.google.android.accessibility.talkback.preference.base.GestureListPreference\n'
    '        android:defaultValue="@string/pref_shortcut_two_step_up_right_default"\n'
    '        android:key="@string/pref_shortcut_two_step_up_right_key"\n'
    '        android:summary="%s"\n'
    '        android:title="@string/title_pref_shortcut_two_step_up_right"/>\n'
    '    <com.google.android.accessibility.talkback.preference.base.GestureListPreference\n'
    '        android:defaultValue="@string/pref_shortcut_two_step_up_left_default"\n'
    '        android:key="@string/pref_shortcut_two_step_up_left_key"\n'
    '        android:summary="%s"\n'
    '        android:title="@string/title_pref_shortcut_two_step_up_left"/>\n'
    '    <com.google.android.accessibility.talkback.preference.base.GestureListPreference\n'
    '        android:defaultValue="@string/pref_shortcut_two_step_down_right_default"\n'
    '        android:key="@string/pref_shortcut_two_step_down_right_key"\n'
    '        android:summary="%s"\n'
    '        android:title="@string/title_pref_shortcut_two_step_down_right"/>\n'
    '    <com.google.android.accessibility.talkback.preference.base.GestureListPreference\n'
    '        android:defaultValue="@string/pref_shortcut_two_step_down_left_default"\n'
    '        android:key="@string/pref_shortcut_two_step_down_left_key"\n'
    '        android:summary="%s"\n'
    '        android:title="@string/title_pref_shortcut_two_step_down_left"/>\n'
    '  </com.google.android.accessibility.material.preference.AccessibilitySuitePreferenceCategory>\n'
    '</PreferenceScreen>')

sub('talkback/src/main/res/values/donottranslate.xml',
    '    <string name="pref_shortcut_3finger_3tap_hold_default">@string/shortcut_value_unassigned</string>',
    '    <string name="pref_shortcut_3finger_3tap_hold_default">@string/shortcut_value_unassigned</string>\n'
    '    <string name="pref_shortcut_two_step_up_right_default">@string/shortcut_value_unassigned</string>\n'
    '    <string name="pref_shortcut_two_step_up_left_default">@string/shortcut_value_unassigned</string>\n'
    '    <string name="pref_shortcut_two_step_down_right_default">@string/shortcut_value_unassigned</string>\n'
    '    <string name="pref_shortcut_two_step_down_left_default">@string/shortcut_value_unassigned</string>')

sub(CONTROLLER,
    '  private final ProcessorPhoneticLetters processorPhoneticLetters;',
    '  private final ProcessorPhoneticLetters processorPhoneticLetters;\n\n'
    '  // Two-step gestures: four assignable pairs of one-finger swipes.\n'
    '  private static final int[] TWO_STEP_FIRST_GESTURE = {\n'
    '    AccessibilityService.GESTURE_SWIPE_UP,\n'
    '    AccessibilityService.GESTURE_SWIPE_UP,\n'
    '    AccessibilityService.GESTURE_SWIPE_DOWN,\n'
    '    AccessibilityService.GESTURE_SWIPE_DOWN,\n'
    '  };\n'
    '  private static final int[] TWO_STEP_SECOND_GESTURE = {\n'
    '    AccessibilityService.GESTURE_SWIPE_RIGHT,\n'
    '    AccessibilityService.GESTURE_SWIPE_LEFT,\n'
    '    AccessibilityService.GESTURE_SWIPE_RIGHT,\n'
    '    AccessibilityService.GESTURE_SWIPE_LEFT,\n'
    '  };\n'
    '  private static final int[] TWO_STEP_PREFERENCE_KEY = {\n'
    '    R.string.pref_shortcut_two_step_up_right_key,\n'
    '    R.string.pref_shortcut_two_step_up_left_key,\n'
    '    R.string.pref_shortcut_two_step_down_right_key,\n'
    '    R.string.pref_shortcut_two_step_down_left_key,\n'
    '  };\n'
    '  private static final long TWO_STEP_TIMEOUT_MS = 450;\n\n'
    '  private final Handler twoStepHandler = new Handler(Looper.getMainLooper());\n'
    '  private Integer pendingTwoStepGestureId;\n'
    '  private String pendingTwoStepAction;\n'
    '  private EventId pendingTwoStepEventId;\n\n'
    '  private final Runnable twoStepTimeout =\n'
    '      new Runnable() {\n'
    '        @Override\n'
    '        public void run() {\n'
    '          performPendingTwoStepAction();\n'
    '        }\n'
    '      };')

sub(CONTROLLER,
    '    LogUtils.v(\n'
    '        LOG_TAG,\n'
    '        "Recognized gesture id: %d [%s] , action: [%s]",\n'
    '        gestureId,\n'
    '        GestureShortcutMapping.getGestureString(service, gestureId),\n'
    '        action);\n'
    '    performAction(action, eventId);',
    '    LogUtils.v(\n'
    '        LOG_TAG,\n'
    '        "Recognized gesture id: %d [%s] , action: [%s]",\n'
    '        gestureId,\n'
    '        GestureShortcutMapping.getGestureString(service, gestureId),\n'
    '        action);\n'
    '    if (handleTwoStepGesture(gestureId, action, eventId)) {\n'
    '      return;\n'
    '    }\n'
    '    performAction(action, eventId);')

sub(CONTROLLER,
    '  public boolean isFingerprintGestureAssigned(int fingerprintGestureId) {',
    '  private boolean isRotorEnabled() {\n'
    '    return SharedPreferencesUtils.getBooleanPref(\n'
    '        SharedPreferencesUtils.getSharedPreferences(service),\n'
    '        service.getResources(),\n'
    '        R.string.pref_sergany_rotor_key,\n'
    '        R.bool.pref_sergany_rotor_default);\n'
    '  }\n\n'
    '  private boolean isTwoStepEnabled() {\n'
    '    return SharedPreferencesUtils.getBooleanPref(\n'
    '        SharedPreferencesUtils.getSharedPreferences(service),\n'
    '        service.getResources(),\n'
    '        R.string.pref_sergany_two_step_key,\n'
    '        R.bool.pref_sergany_two_step_default);\n'
    '  }\n\n'
    '  private String twoStepAssignedAction(int firstGestureId, int secondGestureId) {\n'
    '    SharedPreferences prefs = SharedPreferencesUtils.getSharedPreferences(service);\n'
    '    String unassigned = service.getString(R.string.shortcut_value_unassigned);\n'
    '    for (int i = 0; i < TWO_STEP_FIRST_GESTURE.length; i++) {\n'
    '      if (TWO_STEP_FIRST_GESTURE[i] == firstGestureId\n'
    '          && TWO_STEP_SECOND_GESTURE[i] == secondGestureId) {\n'
    '        String action =\n'
    '            prefs.getString(\n'
    '                service.getString(TWO_STEP_PREFERENCE_KEY[i]),\n'
    '                service.getString(R.string.shortcut_value_unassigned));\n'
    '        return TextUtils.equals(action, unassigned) ? null : action;\n'
    '      }\n'
    '    }\n'
    '    return null;\n'
    '  }\n\n'
    '  private boolean hasTwoStepPairStartingWith(int gestureId) {\n'
    '    for (int i = 0; i < TWO_STEP_FIRST_GESTURE.length; i++) {\n'
    '      if (TWO_STEP_FIRST_GESTURE[i] == gestureId\n'
    '          && twoStepAssignedAction(\n'
    '                  TWO_STEP_FIRST_GESTURE[i], TWO_STEP_SECOND_GESTURE[i])\n'
    '              != null) {\n'
    '        return true;\n'
    '      }\n'
    '    }\n'
    '    return false;\n'
    '  }\n\n'
    '  private void performPendingTwoStepAction() {\n'
    '    String action = pendingTwoStepAction;\n'
    '    EventId eventId = pendingTwoStepEventId;\n'
    '    pendingTwoStepGestureId = null;\n'
    '    pendingTwoStepAction = null;\n'
    '    pendingTwoStepEventId = null;\n'
    '    if (action != null && eventId != null) {\n'
    '      performAction(action, eventId);\n'
    '    }\n'
    '  }\n\n'
    '  /**\n'
    '   * Returns true when the gesture has been consumed by the two-step machinery: either it\n'
    '   * started an assigned pair and is being held, or it completed one.\n'
    '   */\n'
    '  private boolean handleTwoStepGesture(int gestureId, String action, EventId eventId) {\n'
    '    if (!isTwoStepEnabled()) {\n'
    '      return false;\n'
    '    }\n'
    '    if (pendingTwoStepGestureId != null) {\n'
    '      int first = pendingTwoStepGestureId;\n'
    '      String comboAction = twoStepAssignedAction(first, gestureId);\n'
    '      twoStepHandler.removeCallbacks(twoStepTimeout);\n'
    '      if (comboAction != null) {\n'
    '        pendingTwoStepGestureId = null;\n'
    '        pendingTwoStepAction = null;\n'
    '        pendingTwoStepEventId = null;\n'
    '        performAction(comboAction, eventId);\n'
    '        return true;\n'
    '      }\n'
    '      // Not an assigned pair: run the first gesture now, then let this one through.\n'
    '      performPendingTwoStepAction();\n'
    '      return false;\n'
    '    }\n'
    '    if (hasTwoStepPairStartingWith(gestureId)) {\n'
    '      pendingTwoStepGestureId = gestureId;\n'
    '      pendingTwoStepAction = action;\n'
    '      pendingTwoStepEventId = eventId;\n'
    '      twoStepHandler.postDelayed(twoStepTimeout, TWO_STEP_TIMEOUT_MS);\n'
    '      return true;\n'
    '    }\n'
    '    return false;\n'
    '  }\n\n'
    '  public boolean isFingerprintGestureAssigned(int fingerprintGestureId) {')

# The focused text cut into pieces, one menu item per piece: by paragraph, by sentence, by word
# or by character. Reading a long message a sentence at a time, or checking a number character by
# character, without hunting for a cursor. Nothing runs on the focus path: the text is split when
# the TalkBack menu opens on a node, and a piece is spoken only when its item is activated.

MENURULES = 'talkback/src/main/java/com/google/android/accessibility/talkback/menurules/'

sub('talkback/src/main/res/values/integers.xml',
    '    <item name="text_formatting" type="id" />',
    '    <item name="text_formatting" type="id" />\n'
    '    <item name="split_reading_menu" type="id" />')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '    RULE_SUMMARIZE_VIEW(R.id.summarize_view_menu);',
    '    RULE_SUMMARIZE_VIEW(R.id.summarize_view_menu),\n'
    '    RULE_SPLIT_READING(R.id.split_reading_menu);')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '  private final NodeMenuRule ruleScreenOverview;',
    '  private final NodeMenuRule ruleScreenOverview;\n'
    '  private final NodeMenuRule ruleSplitReading;')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '    ruleScreenOverview = new RuleScreenOverview(pipeline, analytics);',
    '    ruleScreenOverview = new RuleScreenOverview(pipeline, analytics);\n'
    '    ruleSplitReading = new RuleSplitReading(pipeline);')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '      case RULE_SUMMARIZE_VIEW -> ruleScreenOverview;',
    '      case RULE_SUMMARIZE_VIEW -> ruleScreenOverview;\n'
    '      case RULE_SPLIT_READING -> ruleSplitReading;')

sub('talkback/src/main/java/com/google/android/accessibility/talkback/contextmenu/'
    'TalkbackMenuProcessor.java',
    '    // Navigation\n'
    '    addItemOrSubMenuForCurrentNode(\n'
    '        menu, R.id.granularity_menu, R.string.title_granularity, ORDER_NAVIGATION);',
    '    // Navigation\n'
    '    addItemOrSubMenuForCurrentNode(\n'
    '        menu, R.id.granularity_menu, R.string.title_granularity, ORDER_NAVIGATION);\n'
    '    // Split reading\n'
    '    addItemOrSubMenuForCurrentNode(\n'
    '        menu, R.id.split_reading_menu, R.string.title_sergany_split_reading,\n'
    '        ORDER_NAVIGATION);')

# It is a reading tool, not an action of the node, so it stays out of the spoken action hints.
sub(MENURULES + 'NodeMenuRuleProcessor.java',
    '      if (rule == MenuRules.RULE_GRANULARITY\n'
    '          || rule == MenuRules.RULE_IMAGE_CAPTION',
    '      if (rule == MenuRules.RULE_GRANULARITY\n'
    '          || rule == MenuRules.RULE_SPLIT_READING\n'
    '          || rule == MenuRules.RULE_IMAGE_CAPTION')


sub('talkback/src/main/res/values/bools.xml',
    '    <bool name="pref_sergany_two_step_default">true</bool>',
    '    <bool name="pref_sergany_two_step_default">true</bool>\n'
    '    <bool name="pref_sergany_split_reading_default">true</bool>')

sub('talkback/src/main/res/xml/advanced_preferences.xml',
    '    <com.google.android.accessibility.material.preference.AccessibilitySuiteSwitchPreference\n'
    '        android:defaultValue="@bool/pref_sergany_two_step_default"\n'
    '        android:key="@string/pref_sergany_two_step_key"\n'
    '        android:summary="@string/summary_pref_sergany_two_step"\n'
    '        android:title="@string/title_pref_sergany_two_step" />\n',
    '    <com.google.android.accessibility.material.preference.AccessibilitySuiteSwitchPreference\n'
    '        android:defaultValue="@bool/pref_sergany_two_step_default"\n'
    '        android:key="@string/pref_sergany_two_step_key"\n'
    '        android:summary="@string/summary_pref_sergany_two_step"\n'
    '        android:title="@string/title_pref_sergany_two_step" />\n'
    '    <com.google.android.accessibility.material.preference.AccessibilitySuiteSwitchPreference\n'
    '        android:defaultValue="@bool/pref_sergany_split_reading_default"\n'
    '        android:key="@string/pref_sergany_split_reading_key"\n'
    '        android:summary="@string/summary_pref_sergany_split_reading"\n'
    '        android:title="@string/title_pref_sergany_split_reading" />\n')


# ------------------------------------- split reading: the list stays open
#
# Activating a piece speaks it, and the menu stays on screen so the next swipe is the next piece.
# Stock TalkBack dismisses the menu on every item, which would make hearing one sentence twice a
# matter of opening the menu again. Three small edits: a per-item flag, one condition where the
# menu is dismissed, and the focus-restore rule that normally follows a click.

CONTEXT_MENU_ITEM = (
    'talkback/src/main/java/com/google/android/accessibility/talkback/contextmenu/'
    'ContextMenuItem.java')
LIST_MENU_MANAGER = (
    'talkback/src/main/java/com/google/android/accessibility/talkback/contextmenu/'
    'ListMenuManager.java')

sub(CONTEXT_MENU_ITEM,
    '  private boolean needRestoreFocus = false;',
    '  private boolean needRestoreFocus = false;\n'
    '  private boolean keepMenuOpen = false;')

sub(CONTEXT_MENU_ITEM,
    '  /**\n'
    '   * Returns whether menu should restore focus on next screen change.',
    '  /** Keeps the menu on screen after this item is activated, for items that only speak. */\n'
    '  public void setKeepMenuOpen(boolean keep) {\n'
    '    keepMenuOpen = keep;\n'
    '  }\n\n'
    '  /** Returns whether the menu stays on screen after this item is activated. */\n'
    '  public boolean isKeepMenuOpen() {\n'
    '    return keepMenuOpen;\n'
    '  }\n\n'
    '  /**\n'
    '   * Returns whether menu should restore focus on next screen change.')

sub(LIST_MENU_MANAGER,
    '              if (currentDialog != null && currentDialog.isShowing()) {',
    '              if (!menuItem.isKeepMenuOpen()\n'
    '                  && currentDialog != null\n'
    '                  && currentDialog.isShowing()) {')

sub(MENURULES + 'NodeMenuRuleProcessor.java',
    '  private static void setNodeMenuDefaultCloseRules(ContextMenuItem menuItem) {\n'
    '    menuItem.setNeedRestoreFocus(true);',
    '  private static void setNodeMenuDefaultCloseRules(ContextMenuItem menuItem) {\n'
    '    // An item that keeps the menu open has no window change to restore focus after.\n'
    '    menuItem.setNeedRestoreFocus(!menuItem.isKeepMenuOpen());')


# ------------------------------------------------------- renames: no AI labels
#
# Upstream names its image-description and voice-command features after the model behind them.
# The user wants plain, settings-page names instead: what the thing does, not what powers it.
# Only user-visible text changes, never a resource key and never a prompt, so nothing that works
# stops working. The three prompts sent to the model are left exactly as they are.

EN_STRINGS = 'talkback/src/main/res/values/strings.xml'
AR_STRINGS = 'talkback/src/main/res/values-ar/strings.xml'


def set_string(path, name, value):
    """Replaces the whole value of a string resource, keeping its key and attributes."""
    p = root / path
    s = p.read_text(encoding='utf-8')
    pattern = re.compile(r'(<string name="%s"[^>]*>)(.*?)(</string>)' % re.escape(name), re.S)
    assert pattern.search(s), 'string missing: %s in %s' % (name, path)
    p.write_text(
        pattern.sub(lambda m: m.group(1) + value + m.group(3), s, count=1), encoding='utf-8')


def replace_in_string(path, name, old, new):
    """Replaces a phrase inside one string resource, leaving the rest of it untouched."""
    p = root / path
    s = p.read_text(encoding='utf-8')
    pattern = re.compile(r'(<string name="%s"[^>]*>)(.*?)(</string>)' % re.escape(name), re.S)
    m = pattern.search(s)
    assert m, 'string missing: %s in %s' % (name, path)
    assert old in m.group(2), 'phrase missing in %s: %r' % (name, old[:60])
    value = m.group(2).replace(old, new)
    p.write_text(
        pattern.sub(lambda mm: mm.group(1) + value + mm.group(3), s, count=1), encoding='utf-8')


def replace_sentence(path, name, anchor, new_sentence):
    """Replaces the sentence that contains anchor, from its start to its full stop.

    Paragraphs are split on the stored separator first, so the separators themselves and the rest
    of the message are kept exactly as upstream wrote them.
    """
    p = root / path
    s = p.read_text(encoding='utf-8')
    pattern = re.compile(r'(<string name="%s"[^>]*>)(.*?)(</string>)' % re.escape(name), re.S)
    m = pattern.search(s)
    assert m, 'string missing: %s in %s' % (name, path)
    separator = '\\n\\n'
    pieces = m.group(2).split(separator)
    for index, piece in enumerate(pieces):
        if anchor in piece:
            sentence = re.compile(r'[^.]*' + re.escape(anchor) + r'[^.]*\.')
            assert sentence.search(piece), 'no sentence with %r in %s' % (anchor, name)
            pieces[index] = sentence.sub(new_sentence, piece, count=1)
            break
    else:
        raise AssertionError('anchor not found: %r in %s' % (anchor, name))
    value = separator.join(pieces)
    p.write_text(
        pattern.sub(lambda mm: mm.group(1) + value + mm.group(3), s, count=1), encoding='utf-8')



RENAMES = [
    # English
    (EN_STRINGS, 'set', 'title_pref_gemini_settings', '', 'Voice command settings'),
    (EN_STRINGS, 'set', 'title_pref_gemini_enabled', '', 'Voice commands'),
    (EN_STRINGS, 'set', 'summary_pref_gemini_support_enabled', '', 'Voice commands are on'),
    (EN_STRINGS, 'set', 'summary_pref_gemini_support_disabled', '', 'Voice commands are off'),
    (EN_STRINGS, 'set', 'gemini_enable_dialog_title', '', 'Use voice commands in TalkBack'),
    (EN_STRINGS, 'set', 'gemini_disable_dialog_message', '', 'Screen understanding'),
    (EN_STRINGS, 'set', 'disable_gemini_dialog_subtext', '',
     'Turn on to enable screen understanding'),
    (EN_STRINGS, 'set', 'powered_by_gemini', '', 'Powered by Google'),
    (EN_STRINGS, 'set', 'message_aifeature_downloading', '',
     'Downloading image description data. This may take a while. You\u2019ll be notified when'
     ' it\u2019s complete.'),
    (EN_STRINGS, 'set', 'message_aifeature_download_complete', '',
     'Image descriptions downloaded. TalkBack can now describe images.'),
    (EN_STRINGS, 'set', 'gemini_error_parsing_result', '', 'Could not read the description'),
    (EN_STRINGS, 'rep', 'title_pref_category_automatic_description_summary',
     'detailed AI image descriptions', 'detailed image descriptions'),
    (EN_STRINGS, 'rep', 'dialog_message_detailed_ai_description',
     'Generative AI is experimental, so it will make mistakes.',
     'Image descriptions are experimental, so they will make mistakes.'),
    (EN_STRINGS, 'rep', 'dialog_message_on_device_ai_description',
     'Generative AI is experimental, so it will make mistakes.',
     'Image descriptions are experimental, so they will make mistakes.'),
    (EN_STRINGS, 'rep', 'dialog_message_on_device_detailed_ai_promotion',
     'Generative AI is experimental, so it will make mistakes.',
     'Image descriptions are experimental, so they will make mistakes.'),
    (EN_STRINGS, 'rep', 'dialog_message_on_device_ai_model_download',
     'Generative AI is experimental, so it will make mistakes.',
     'Image descriptions are experimental, so they will make mistakes.'),
    (EN_STRINGS, 'rep', 'dialog_message_detailed_ai_promotion',
     'Detailed image descriptions are powered by generative AI.',
     'Detailed image descriptions are provided by Google.'),
    (EN_STRINGS, 'rep', 'dialog_message_detailed_ai_promotion',
     'Generative AI is experimental, so it will make mistakes.',
     'Image descriptions are experimental, so they will make mistakes.'),
    (EN_STRINGS, 'rep', 'dialog_message_screen_overview_promotion',
     'Generative AI is experimental, so it will make mistakes.',
     'Screen descriptions are experimental, so they will make mistakes.'),
    (EN_STRINGS, 'rep', 'describe_screen_and_qna_title',
     'New languages for Describe screen and Ask Gemini',
     'New languages for Describe screen and Ask about this screen'),
    (EN_STRINGS, 'rep', 'describe_screen_and_qna_content',
     'Ask Gemini', 'Ask about this screen'),
    (EN_STRINGS, 'rep', 'image_qna_button_text', 'Ask Gemini', 'Ask about this image'),
    (EN_STRINGS, 'rep', 'image_qna_typing_button_text',
     'Type question for Gemini', 'Type a question about this image'),

    # Arabic: the same features, said the way a settings page would say them.
    (AR_STRINGS, 'set', 'title_pref_gemini_settings', '', '\u200fإعدادات الأوامر الصوتية'),
    (AR_STRINGS, 'set', 'title_pref_gemini_enabled', '', '\u200fالأوامر الصوتية'),
    (AR_STRINGS, 'set', 'summary_pref_gemini_support_enabled', '',
     '\u200fالأوامر الصوتية مُفعَّلة'),
    (AR_STRINGS, 'set', 'summary_pref_gemini_support_disabled', '',
     '\u200fالأوامر الصوتية غير مُفعَّلة'),
    (AR_STRINGS, 'set', 'gemini_enable_dialog_title', '',
     '\u200fاستخدام الأوامر الصوتية في TalkBack'),
    (AR_STRINGS, 'set', 'gemini_disable_dialog_message', '',
     '\u200fالتعرُّف على محتوى الشاشة'),
    (AR_STRINGS, 'set', 'disable_gemini_dialog_subtext', '',
     '\u200fفعِّل الميزة للسماح بالتعرُّف على محتوى الشاشة'),
    (AR_STRINGS, 'set', 'powered_by_gemini', '', 'بدعم من Google'),
    (AR_STRINGS, 'set', 'message_aifeature_downloading', '',
     'جارٍ تنزيل بيانات أوصاف الصور. قد يستغرق التنزيل بعض الوقت، وستتلقّى إشعارًا عند اكتماله.'),
    (AR_STRINGS, 'set', 'message_aifeature_download_complete', '',
     '\u200fاكتمل تنزيل أوصاف الصور. بإمكان TalkBack الآن وصف الصور.'),
    (AR_STRINGS, 'set', 'gemini_error_parsing_result', '', '\u200fتعذّرت قراءة الوصف'),
    (AR_STRINGS, 'set', 'image_qna_button_text', '', '\u200fاسأل عن هذه الصورة'),
    (AR_STRINGS, 'set', 'image_qna_typing_button_text', '',
     '\u200fكتابة سؤال عن هذه الصورة'),
    (AR_STRINGS, 'rep', 'title_pref_category_automatic_description_summary',
     ' للصور من إنشاء الذكاء الاصطناعي', ' للصور'),
    (AR_STRINGS, 'sentence', 'dialog_message_detailed_ai_description', 'الذكاء',
     'ما زالت أوصاف الصور في مرحلة تجريبية، لذا قد تقدِّم معلومات غير دقيقة.'),
    (AR_STRINGS, 'sentence', 'dialog_message_on_device_ai_description', 'الذكاء',
     'إنّ أوصاف الصور في مرحلة تجريبية، لذا قد تقدِّم معلومات غير دقيقة.'),
    (AR_STRINGS, 'sentence', 'dialog_message_on_device_ai_model_download', 'الذكاء',
     'إنّ أوصاف الصور في مرحلة تجريبية، لذا قد تقدِّم معلومات غير دقيقة.'),
    (AR_STRINGS, 'sentence', 'dialog_message_on_device_detailed_ai_promotion', 'الذكاء',
     'أوصاف الصور في مرحلة تجريبية، لذا قد تقدِّم معلومات غير دقيقة.'),
    (AR_STRINGS, 'sentence', 'dialog_message_detailed_ai_promotion', 'الذكاء',
     'أوصاف الصور المفصَّلة تُقدَّم من Google.'),
    (AR_STRINGS, 'sentence', 'dialog_message_detailed_ai_promotion', 'الذكاء',
     'أوصاف الصور في مرحلة تجريبية، لذا قد تقدِّم معلومات غير دقيقة.'),
    (AR_STRINGS, 'sentence', 'dialog_message_screen_overview_promotion', 'الذكاء',
     'يُرجى العِلم بأنّ أوصاف الشاشة في مرحلة تجريبية، لذا قد تقدِّم معلومات غير دقيقة.'),
    (AR_STRINGS, 'rep', 'describe_screen_and_qna_title', 'اسأل Gemini', 'اسأل عن هذه الشاشة'),
    (AR_STRINGS, 'rep', 'describe_screen_and_qna_content', 'اسأل Gemini', 'اسأل عن هذه الشاشة'),
]


for _path, _kind, _name, _old, _new in RENAMES:
    if _kind == 'set':
        set_string(_path, _name, _new)
    elif _kind == 'sentence':
        replace_sentence(_path, _name, _old, _new)
    else:
        replace_in_string(_path, _name, _old, _new)


# The English regional resources carry their own copies of the same labels, so the same plain
# wording goes into each of them. Other languages keep Google's own translations; rewriting those
# by machine would read worse than leaving them, and he reads Arabic.
def try_set_string(path, name, value):
    try:
        set_string(path, name, value)
        return True
    except AssertionError:
        return False


def try_replace_in_string(path, name, old, new):
    try:
        replace_in_string(path, name, old, new)
        return True
    except AssertionError:
        return False


ENGLISH_LOCALES = [
    'talkback/src/main/res/values-en-rAU/strings.xml',
    'talkback/src/main/res/values-en-rGB/strings.xml',
    'talkback/src/main/res/values-en-rIN/strings.xml',
]

for _locale in ENGLISH_LOCALES:
    for _path, _kind, _name, _old, _new in RENAMES:
        if _path != EN_STRINGS:
            continue
        if _kind == 'set':
            try_set_string(_locale, _name, _new)
        elif _kind == 'sentence':
            try:
                replace_sentence(_locale, _name, _old, _new)
            except AssertionError:
                pass
        else:
            try_replace_in_string(_locale, _name, _old, _new)


# One menu, "Sergany tools", on the focused text: clear the field, copy, add to the clipboard,
# save to favourites, choose the keyboard, what this build copied before, what the user kept, and
# the links and numbers on the screen. Every entry does something; nothing runs until it is used.


sub('talkback/src/main/res/values/integers.xml',
    '    <item name="split_reading_menu" type="id" />',
    '    <item name="split_reading_menu" type="id" />\n'
    '    <item name="sergany_tools_menu" type="id" />')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '    RULE_SPLIT_READING(R.id.split_reading_menu);',
    '    RULE_SPLIT_READING(R.id.split_reading_menu),\n'
    '    RULE_TEXT_TOOLS(R.id.sergany_tools_menu);')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '  private final NodeMenuRule ruleSplitReading;',
    '  private final NodeMenuRule ruleSplitReading;\n'
    '  private final NodeMenuRule ruleTextTools;')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '    ruleSplitReading = new RuleSplitReading(pipeline);',
    '    ruleSplitReading = new RuleSplitReading(pipeline);\n'
    '    ruleTextTools = new RuleTextTools(pipeline);')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '      case RULE_SPLIT_READING -> ruleSplitReading;',
    '      case RULE_SPLIT_READING -> ruleSplitReading;\n'
    '      case RULE_TEXT_TOOLS -> ruleTextTools;')

sub('talkback/src/main/java/com/google/android/accessibility/talkback/contextmenu/'
    'TalkbackMenuProcessor.java',
    '    // Split reading\n'
    '    addItemOrSubMenuForCurrentNode(\n'
    '        menu, R.id.split_reading_menu, R.string.title_sergany_split_reading,\n'
    '        ORDER_NAVIGATION);',
    '    // Split reading\n'
    '    addItemOrSubMenuForCurrentNode(\n'
    '        menu, R.id.split_reading_menu, R.string.title_sergany_split_reading,\n'
    '        ORDER_NAVIGATION);\n'
    '    // Sergany tools\n'
    '    addItemOrSubMenuForCurrentNode(\n'
    '        menu, R.id.sergany_tools_menu, R.string.title_sergany_tools, ORDER_ACTIONS);')

sub(MENURULES + 'NodeMenuRuleProcessor.java',
    '      if (rule == MenuRules.RULE_GRANULARITY\n'
    '          || rule == MenuRules.RULE_SPLIT_READING',
    '      if (rule == MenuRules.RULE_GRANULARITY\n'
    '          || rule == MenuRules.RULE_SPLIT_READING\n'
    '          || rule == MenuRules.RULE_TEXT_TOOLS')


sub('talkback/src/main/res/values/bools.xml',
    '    <bool name="pref_sergany_split_reading_default">true</bool>',
    '    <bool name="pref_sergany_split_reading_default">true</bool>\n'
    '    <bool name="pref_sergany_tools_default">true</bool>\n'
    '    <bool name="pref_sergany_sounds_default">true</bool>')

sub('talkback/src/main/res/xml/advanced_preferences.xml',
    '        android:title="@string/title_pref_sergany_split_reading" />\n',
    '        android:title="@string/title_pref_sergany_split_reading" />\n'
    '    <com.google.android.accessibility.material.preference.AccessibilitySuiteSwitchPreference\n'
    '        android:defaultValue="@bool/pref_sergany_tools_default"\n'
    '        android:key="@string/pref_sergany_tools_key"\n'
    '        android:summary="@string/summary_pref_sergany_tools"\n'
    '        android:title="@string/title_pref_sergany_tools" />\n')
# ------------------------------------------------------------- feature 6: earcons
#
# The fork's own earcon set: short, dry sounds generated from tools/earcons.py, played through the
# one place TalkBack already sends every earcon to, FeedbackController.playAuditory. The setting
# picks the fork's set or TalkBack's original one; nothing else about playback changes.

FEEDBACK_CONTROLLER = (
    'utils/src/main/java/com/google/android/accessibility/utils/output/FeedbackController.java')

sub(FEEDBACK_CONTROLLER,
    'import java.util.HashMap;',
    'import java.util.HashMap;\n'
    'import java.util.Map;')

sub(FEEDBACK_CONTROLLER,
    'import com.google.android.accessibility.utils.R;',
    'import com.google.android.accessibility.utils.R;\n'
    'import com.google.android.accessibility.utils.SharedPreferencesUtils;')

sub(FEEDBACK_CONTROLLER,
    '  /** Map from the resource IDs of loaded sounds to SoundPool sound IDs. */\n'
    '  private final SparseIntArray mSoundIds = new SparseIntArray();',
    '  /** Map from the resource IDs of loaded sounds to SoundPool sound IDs. */\n'
    '  private final SparseIntArray mSoundIds = new SparseIntArray();\n\n'
    '  /** TalkBack earcon name to the fork file that replaces it. */\n'
    '  private static final Map<String, String> SERGANY_SOUND_NAMES =\n'
    '      new HashMap<String, String>() {\n'
    '        {\n'
    '          put("focus", "focus");\n'
    '          put("focus_actionable", "focus");\n'
    '          put("tick", "activate");\n'
    '          put("long_clicked", "toggle");\n'
    '          put("view_entered", "list_start");\n'
    '          put("complete", "list_end");\n'
    '          put("typo", "error");\n'
    '          put("gesture_begin", "edge");\n'
    '          put("gesture_end", "edge");\n'
    '        }\n'
    '      };\n\n'
    '  /** Preference that selects the fork earcons over TalkBack ones. */\n'
    '  private static final String SERGANY_SOUNDS_KEY = "pref_sergany_sounds_key";\n\n'
    '  /** TalkBack earcon to the fork replacement, filled the first time each one plays. */\n'
    '  private final SparseIntArray mSerganySounds = new SparseIntArray();')

sub(FEEDBACK_CONTROLLER,
    '    if (!mAuditoryEnabled || resId == 0) {\n'
    '      return;\n'
    '    }\n'
    '    LogUtils.v(TAG, "playAuditory() resId=%d eventId=%s", resId, eventId);',
    '    if (!mAuditoryEnabled || resId == 0) {\n'
    '      return;\n'
    '    }\n'
    '    resId = serganySound(resId);\n'
    '    LogUtils.v(TAG, "playAuditory() resId=%d eventId=%s", resId, eventId);')

sub(FEEDBACK_CONTROLLER,
    '  /** Interrupts all ongoing feedback. */',
    '  /**\n'
    '   * Returns the fork earcon for a TalkBack one, or the same id when the fork set is off or the\n'
    '   * sound has no replacement. The answer is cached, so a play costs one lookup.\n'
    '   */\n'
    '  private int serganySound(int resId) {\n'
    '    if (!SharedPreferencesUtils.getSharedPreferences(mContext)\n'
    '        .getBoolean(SERGANY_SOUNDS_KEY, true)) {\n'
    '      return resId;\n'
    '    }\n'
    '    int known = mSerganySounds.get(resId, -1);\n'
    '    if (known != -1) {\n'
    '      return known;\n'
    '    }\n'
    '    int replacement = resId;\n'
    '    try {\n'
    '      String name = mResources.getResourceEntryName(resId);\n'
    '      String forkName = SERGANY_SOUND_NAMES.get(name);\n'
    '      int candidate =\n'
    '          mResources.getIdentifier(\n'
    '              "sergany_" + (forkName == null ? name : forkName),\n'
    '              "raw",\n'
    '              mContext.getPackageName());\n'
    '      if (candidate != 0) {\n'
    '        replacement = candidate;\n'
    '      }\n'
    '    } catch (Resources.NotFoundException notFound) {\n'
    '      // A sound with no entry name keeps its own file.\n'
    '    }\n'
    '    mSerganySounds.put(resId, replacement);\n'
    '    return replacement;\n'
    '  }\n\n'
    '  /** Interrupts all ongoing feedback. */')

# The earcon files come from the generator, so the set is readable source rather than binaries.
_spec = importlib.util.spec_from_file_location('fork_earcons', fork / 'tools' / 'earcons.py')
_earcons = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_earcons)
_earcons.generate(root / 'talkback/src/main/res/raw')

sub('talkback/src/main/res/xml/advanced_preferences.xml',
    '        android:title="@string/title_pref_sergany_tools" />\n',
    '        android:title="@string/title_pref_sergany_tools" />\n'
    '    <com.google.android.accessibility.material.preference.AccessibilitySuiteSwitchPreference\n'
    '        android:defaultValue="@bool/pref_sergany_sounds_default"\n'
    '        android:key="@string/pref_sergany_sounds_key"\n'
    '        android:summary="@string/summary_pref_sergany_sounds"\n'
    '        android:title="@string/title_pref_sergany_sounds" />\n')

# The files the fork adds, then the strings every feature above refers to.
copy_overlay()
append_strings('talkback/src/main/res/values/strings.xml', 'strings-en.xml')
append_strings('talkback/src/main/res/values-ar/strings.xml', 'strings-ar.xml')

print('patched: overlay, packaging, list browsing, reading unit gestures, two-step gestures,'
      ' split reading, plain labels, tools menu')
