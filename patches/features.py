"""Source changes applied to the pinned upstream TalkBack tree before the build.

Every change is an exact string replacement with an assertion, so if upstream ever
moves the code the build fails loudly instead of shipping a half-patched tree.

Two groups:
  1. packaging  - what makes this build install beside Google's TalkBack.
  2. features   - behaviour we add. Each feature is its own section and its own APK.
"""

import pathlib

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


print(
    'patched: packaging + list browsing + rotor + two-step gestures + split reading'
    ' + settings section')
