"""Source changes applied to the pinned upstream TalkBack tree before the build.

Every change is an exact string replacement with an assertion, so if upstream ever
moves the code the build fails loudly instead of shipping a half-patched tree.

Two groups:
  1. packaging  - what makes this build install beside Google's TalkBack.
  2. features   - behaviour we add. Each feature is its own section and its own APK.
"""

import pathlib
import re

root = pathlib.Path('src')

SEARCH_STRATEGY = (
    'talkback/src/main/java/com/google/android/accessibility/talkback/actor/search/'
    'SearchScreenNodeStrategy.java'
)
SEARCH_OVERLAY = (
    'talkback/src/main/java/com/google/android/accessibility/talkback/actor/search/'
    'SearchScreenOverlay.java'
)


def sub(path, old, new):
    p = root / path
    s = p.read_text(encoding='utf-8')
    assert old in s, 'pattern missing in %s: %r' % (path, old[:80])
    p.write_text(s.replace(old, new, 1), encoding='utf-8')

def copy_new(path, content):
    """Adds a file the upstream tree does not have."""
    p = root / path
    assert not p.exists(), 'file already exists: %s' % path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding='utf-8')


def write_new(path, content):
    """Adds a file that the upstream tree does not have."""
    p = root / path
    assert not p.exists(), 'file already exists: %s' % path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding='utf-8')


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
sub('talkback/src/main/res/values/strings.xml',
    '<string name="title_show_screen_search">Screen search</string>',
    '<string name="title_show_screen_search">List browsing</string>')

sub('talkback/src/main/res/values/strings.xml',
    '<string name="summary_perform_screen_search">Enter a search term to find that text on the screen</string>',
    '<string name="summary_perform_screen_search">List every item on this screen, filter the list by typing, and jump to an item</string>')

# ------------------------------------------- settings: the Sergany features section
#
# Every feature we add is listed here with a switch and one spoken line, so the user
# can hear what is in the build and turn anything off. The switches are read by the
# code paths below; none of them defaults to something that runs in the background.

STRINGS = 'talkback/src/main/res/values/strings.xml'

sub(STRINGS,
    '    <string name="summary_perform_screen_search">List every item on this screen, filter the list by typing, and jump to an item</string>',
    '    <string name="summary_perform_screen_search">List every item on this screen, filter the list by typing, and jump to an item</string>\n'
    '  <string name="title_pref_sergany_category">Sergany features</string>\n'
    '  <string name="pref_category_sergany_key">pref_category_sergany_key</string>\n'
    '  <string name="title_pref_sergany_list_browsing">List browsing</string>\n'
    '  <string name="summary_pref_sergany_list_browsing">List every item on the screen as one list, filter it by typing, and jump to an item</string>\n'
    '  <string name="pref_sergany_list_browsing_key">pref_sergany_list_browsing_key</string>\n'
    '  <string name="title_pref_sergany_rotor">Reading granularity gestures</string>\n'
    '  <string name="summary_pref_sergany_rotor">Three-finger swipe left or right changes what left and right navigation moves by: character, then word, then line</string>\n'
    '  <string name="pref_sergany_rotor_key">pref_sergany_rotor_key</string>\n'
    '  <string name="title_pref_sergany_two_step">Two-step gestures</string>\n'
    '  <string name="summary_pref_sergany_two_step">Pair two gestures into one action, for example swipe up then right. Nothing is delayed until a pair is assigned in Gestures</string>\n'
    '  <string name="pref_sergany_two_step_key">pref_sergany_two_step_key</string>\n'
    '  <string name="shortcut_next_granularity">Next reading granularity</string>\n'
    '  <string name="shortcut_previous_granularity">Previous reading granularity</string>\n'
    '  <string name="two_step_gestures_title">Two-step gestures</string>\n'
    '  <string name="pref_category_two_step_shortcuts_key">pref_category_two_step_shortcuts_key</string>\n'
    '  <string name="title_pref_shortcut_two_step_up_right">Swipe up then right</string>\n'
    '  <string name="title_pref_shortcut_two_step_up_left">Swipe up then left</string>\n'
    '  <string name="title_pref_shortcut_two_step_down_right">Swipe down then right</string>\n'
    '  <string name="title_pref_shortcut_two_step_down_left">Swipe down then left</string>\n'
    '  <string name="pref_shortcut_two_step_up_right_key">pref_shortcut_two_step_up_right_key</string>\n'
    '  <string name="pref_shortcut_two_step_up_left_key">pref_shortcut_two_step_up_left_key</string>\n'
    '  <string name="pref_shortcut_two_step_down_right_key">pref_shortcut_two_step_down_right_key</string>\n'
    '  <string name="pref_shortcut_two_step_down_left_key">pref_shortcut_two_step_down_left_key</string>')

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

# The two new files, kept here so the build fetches one script and nothing else.
# Raw strings: the backslash escapes in the Java stay Java's, not Python's.
RULE_SPLIT_READING_JAVA = r'''/*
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
 * Split reading: the focused text is cut into pieces and every piece is one item in a submenu, so
 * the text can be heard a piece at a time, by paragraph, by sentence, by word or by character.
 *
 * <p>Nothing here runs on the focus path. The text is split only when the TalkBack menu is opened
 * on a node, and a piece is spoken only when its item is activated.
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
      // The menu stays on screen so the next swipe moves to the next piece; the user does not
      // have to open the menu again to hear a sentence a second time.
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
   * The focused text, or the empty string when the node has none. When asked, a node without text
   * of its own is read from its nearest ancestor that has text, so a focus on a container still
   * reads the words inside it.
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

  /**
   * Cuts the text after sentence-ending punctuation, keeping the punctuation with its sentence.
   * Punctuation-only tokens are dropped, so a word list is words, not spaces and commas.
   */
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
'''

SERGANY_STRINGS_AR = r'''<?xml version="1.0" encoding="utf-8"?>
<!--
  Arabic for the strings this fork adds. They live in their own file so the upstream
  translations stay untouched: redefining one of TalkBack's own names here would be a
  duplicate resource in the same configuration and would fail the build.
-->
<resources>
    <string name="title_pref_sergany_category">ميزات سرجاني</string>

    <string name="title_pref_sergany_list_browsing">تصفح العناصر</string>
    <string name="summary_pref_sergany_list_browsing">اعرض كل عنصر على الشاشة في قائمة واحدة، واكتب لتصفية القائمة، ثم انتقل إلى أي عنصر</string>

    <string name="title_pref_sergany_rotor">تغيير وحدة القراءة</string>
    <string name="summary_pref_sergany_rotor">السحب بثلاثة أصابع لليسار أو لليمين يغيّر وحدة التنقل: حرف، ثم كلمة، ثم سطر</string>

    <string name="title_pref_sergany_two_step">الإيماءات المزدوجة</string>
    <string name="summary_pref_sergany_two_step">اجمع إيماءتين في إجراء واحد، مثل السحب لأعلى ثم لليمين. لا يوجد أي تأخير قبل أن تُسند إيماءة مزدوجة من الإعدادات</string>

    <string name="title_pref_sergany_split_reading">القراءة المجزأة</string>
    <string name="summary_pref_sergany_split_reading">استمع إلى النص الذي عليه التركيز على أجزاء: بالفقرة أو بالجملة أو بالكلمة أو بالحرف. افتحها من قائمة توك باك</string>

    <string name="title_sergany_split_reading">القراءة المجزأة</string>
    <string name="sergany_split_by_paragraph">بالفقرة</string>
    <string name="sergany_split_by_sentence">بالجملة</string>
    <string name="sergany_split_by_word">بالكلمة</string>
    <string name="sergany_split_by_character">بالحرف</string>
    <string name="sergany_split_mode_set">القراءة المجزأة: %1$s.</string>
    <string name="sergany_split_mode_hint">افتح القراءة المجزأة مرة أخرى لتستمع إلى النص مقسّمًا بهذه الطريقة.</string>

    <string name="title_sergany_tools">أدوات سرجاني</string>
    <string name="summary_pref_sergany_tools">كل أدوات النص في مكان واحد: تفريغ الحقل، النسخ، الإضافة إلى الحافظة، المفضلة، اختيار لوحة المفاتيح، والروابط والأرقام على الشاشة</string>
    <string name="sergany_tools_clear">تفريغ هذا الحقل</string>
    <string name="sergany_tools_copy">نسخ هذا النص</string>
    <string name="sergany_tools_append">إضافة هذا النص إلى الحافظة</string>
    <string name="sergany_tools_save">حفظ هذا النص في المفضلة</string>
    <string name="sergany_tools_keyboard">اختيار لوحة المفاتيح</string>
    <string name="sergany_tools_keyboard_opening">جارٍ فتح قائمة لوحات المفاتيح</string>
    <string name="sergany_tools_keyboard_failed">تعذّر فتح قائمة لوحات المفاتيح</string>
    <string name="sergany_tools_history_prefix">الحافظة: %1$s</string>
    <string name="sergany_tools_favourite_prefix">المفضلة: %1$s</string>
    <string name="sergany_tools_link_prefix">رابط: %1$s</string>
    <string name="sergany_tools_number_prefix">رقم: %1$s</string>
    <string name="sergany_tools_not_a_field">هذا ليس حقلاً للكتابة</string>
    <string name="sergany_tools_cleared">تم تفريغ الحقل</string>
    <string name="sergany_tools_clear_failed">تعذّر تفريغ الحقل</string>
    <string name="sergany_tools_copied">تم النسخ</string>
    <string name="sergany_tools_saved">تم الحفظ في المفضلة</string>
    <string name="sergany_tools_appended">تمت الإضافة إلى الحافظة</string>
    <string name="sergany_tools_copy_failed">تعذّر النسخ</string>
    <string name="sergany_tools_clipboard_unreadable">لم يسمح الهاتف لـ TalkBack بقراءة الحافظة</string>
    <string name="sergany_tools_no_text">لا يوجد نص هنا</string>
</resources>
'''

# ------------------------------------------------ feature 4: split reading
#
# The focused text cut into pieces, one menu item per piece: by paragraph, by sentence, by word
# or by character. Reading a long message a sentence at a time, or checking a number character by
# character, without hunting for a cursor. Nothing runs on the focus path: the text is split when
# the TalkBack menu opens on a node, and a piece is spoken only when its item is activated.

MENURULES = 'talkback/src/main/java/com/google/android/accessibility/talkback/menurules/'

write_new(MENURULES + 'RuleSplitReading.java', RULE_SPLIT_READING_JAVA)
write_new(
    'talkback/src/main/res/values-ar/sergany_strings.xml', SERGANY_STRINGS_AR)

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

sub(STRINGS,
    '  <string name="pref_sergany_two_step_key">pref_sergany_two_step_key</string>',
    '  <string name="pref_sergany_two_step_key">pref_sergany_two_step_key</string>\n'
    '  <string name="title_pref_sergany_split_reading">Split reading</string>\n'
    '  <string name="summary_pref_sergany_split_reading">Hear the focused text in pieces: by paragraph, by sentence, by word or by character. Open Split reading from the TalkBack menu</string>\n'
    '  <string name="pref_sergany_split_reading_key">pref_sergany_split_reading_key</string>\n'
    '  <string name="pref_sergany_split_mode_key">pref_sergany_split_mode_key</string>\n'
    '  <string name="title_sergany_split_reading">Split reading</string>\n'
    '  <string name="sergany_split_by_paragraph">By paragraph</string>\n'
    '  <string name="sergany_split_by_sentence">By sentence</string>\n'
    '  <string name="sergany_split_by_word">By word</string>\n'
    '  <string name="sergany_split_by_character">By character</string>\n'
    '  <string name="sergany_split_mode_set">Split reading: %1$s.</string>\n'
    '  <string name="sergany_split_mode_hint">Open Split reading again to hear the text split this way.</string>')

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


# ------------------------------------------------- feature 5: the tools menu
#
# One menu, "Sergany tools", on the focused text: clear the field, copy, add to the clipboard,
# save to favourites, choose the keyboard, what this build copied before, what the user kept, and
# the links and numbers on the screen. Every entry does something; nothing runs until it is used.

TOOLS_JAVA = r'''/*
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
 * The Sergany tools menu: the everyday text tools in one place, on the focused text.
 *
 * <p>Every entry does something. Nothing runs on the focus path: the menu is built when it opens,
 * and a store is read or written only when its entry is activated. The two stores keep what this
 * build copied and what the user chose to keep, which is narrower than a system-wide clipboard
 * history, and the entries say so.
 */
public class RuleSerganyTools extends NodeMenuRule {

  private static final int ITEM_ID_CLEAR = 200;
  private static final int ITEM_ID_COPY = 201;
  private static final int ITEM_ID_APPEND = 202;
  private static final int ITEM_ID_SAVE = 203;
  private static final int ITEM_ID_KEYBOARD = 204;
  private static final int ITEM_ID_HISTORY_BASE = 300;
  private static final int ITEM_ID_FAVOURITE_BASE = 400;
  private static final int ITEM_ID_LINK_BASE = 500;

  /** How many stored texts to keep and how many to offer in the menu. */
  private static final int STORE_MAX = 12;

  private static final int STORE_SHOWN = 6;
  private static final int LINKS_SHOWN = 15;
  private static final String SEPARATOR = "\u0001";

  private final Pipeline.FeedbackReturner pipeline;

  public RuleSerganyTools(Pipeline.FeedbackReturner pipeline) {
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

    // The actions on the focused text.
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

    // What the user chose to keep.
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

    // Links, numbers and clickable text on this screen, so they can be reached without hunting.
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

  /** A short version of a stored text, for a menu item that will be read out. */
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

  /** The two stores: what this build copied, and what the user chose to keep. */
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

  /** Clears the focused field, and says so when there is nothing to clear. */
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

  /** Copies the focused text to the clipboard and remembers it. */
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

  /** Puts the focused text on the end of what is already on the clipboard. */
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

  /** Copies a stored text back to the clipboard, ready to paste. */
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

  /** Shows Android's own keyboard picker. */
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

  /** Moves the reading focus to a link, a number or a clickable item on the screen. */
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
}'''

copy_new(MENURULES + 'RuleSerganyTools.java', TOOLS_JAVA)

sub('talkback/src/main/res/values/integers.xml',
    '    <item name="split_reading_menu" type="id" />',
    '    <item name="split_reading_menu" type="id" />\n'
    '    <item name="sergany_tools_menu" type="id" />')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '    RULE_SPLIT_READING(R.id.split_reading_menu);',
    '    RULE_SPLIT_READING(R.id.split_reading_menu),\n'
    '    RULE_SERG_TOOLS(R.id.sergany_tools_menu);')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '  private final NodeMenuRule ruleSplitReading;',
    '  private final NodeMenuRule ruleSplitReading;\n'
    '  private final NodeMenuRule ruleSerganyTools;')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '    ruleSplitReading = new RuleSplitReading(pipeline);',
    '    ruleSplitReading = new RuleSplitReading(pipeline);\n'
    '    ruleSerganyTools = new RuleSerganyTools(pipeline);')

sub(MENURULES + 'NodeMenuRuleCreator.java',
    '      case RULE_SPLIT_READING -> ruleSplitReading;',
    '      case RULE_SPLIT_READING -> ruleSplitReading;\n'
    '      case RULE_SERG_TOOLS -> ruleSerganyTools;')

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
    '          || rule == MenuRules.RULE_SERG_TOOLS')

sub(STRINGS,
    '  <string name="sergany_split_mode_hint">Open Split reading again to hear the text split this way.</string>',
    '  <string name="sergany_split_mode_hint">Open Split reading again to hear the text split this way.</string>\n'
    '  <string name="title_pref_sergany_tools">Sergany tools menu</string>\n'
    '  <string name="summary_pref_sergany_tools">The text tools in one place: clear the field, copy, add to the clipboard, favourites, choose the keyboard, and the links and numbers on the screen</string>\n'
    '  <string name="pref_sergany_tools_key">pref_sergany_tools_key</string>\n'
    '  <string name="pref_sergany_tools_history_key">pref_sergany_tools_history_key</string>\n'
    '  <string name="pref_sergany_tools_favourites_key">pref_sergany_tools_favourites_key</string>\n'
    '  <string name="title_sergany_tools">Sergany tools</string>\n'
    '  <string name="sergany_tools_clear">Clear this field</string>\n'
    '  <string name="sergany_tools_copy">Copy this text</string>\n'
    '  <string name="sergany_tools_append">Add this text to the clipboard</string>\n'
    '  <string name="sergany_tools_save">Save this text to favourites</string>\n'
    '  <string name="sergany_tools_keyboard">Choose keyboard</string>\n'
    '  <string name="sergany_tools_keyboard_opening">Opening the keyboard list</string>\n'
    '  <string name="sergany_tools_keyboard_failed">Could not open the keyboard list</string>\n'
    '  <string name="sergany_tools_history_prefix">Clipboard: %1$s</string>\n'
    '  <string name="sergany_tools_favourite_prefix">Favourite: %1$s</string>\n'
    '  <string name="sergany_tools_link_prefix">Link: %1$s</string>\n'
    '  <string name="sergany_tools_number_prefix">Number: %1$s</string>\n'
    '  <string name="sergany_tools_not_a_field">This is not a text field</string>\n'
    '  <string name="sergany_tools_cleared">Field cleared</string>\n'
    '  <string name="sergany_tools_clear_failed">Could not clear the field</string>\n'
    '  <string name="sergany_tools_copied">Copied</string>\n'
    '  <string name="sergany_tools_saved">Saved to favourites</string>\n'
    '  <string name="sergany_tools_appended">Added to the clipboard</string>\n'
    '  <string name="sergany_tools_copy_failed">Could not copy</string>\n'
    '  <string name="sergany_tools_clipboard_unreadable">The phone did not let TalkBack read the clipboard</string>\n'
    '  <string name="sergany_tools_no_text">No text here</string>')

sub('talkback/src/main/res/values/bools.xml',
    '    <bool name="pref_sergany_split_reading_default">true</bool>',
    '    <bool name="pref_sergany_split_reading_default">true</bool>\n'
    '    <bool name="pref_sergany_tools_default">true</bool>')

sub('talkback/src/main/res/xml/advanced_preferences.xml',
    '        android:title="@string/title_pref_sergany_split_reading" />\n',
    '        android:title="@string/title_pref_sergany_split_reading" />\n'
    '    <com.google.android.accessibility.material.preference.AccessibilitySuiteSwitchPreference\n'
    '        android:defaultValue="@bool/pref_sergany_tools_default"\n'
    '        android:key="@string/pref_sergany_tools_key"\n'
    '        android:summary="@string/summary_pref_sergany_tools"\n'
    '        android:title="@string/title_pref_sergany_tools" />\n')


print(
    'patched: packaging + list browsing + rotor + two-step gestures + split reading'
    ' + settings section')
