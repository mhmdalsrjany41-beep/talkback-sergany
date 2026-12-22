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

print('patched: packaging + list browsing + rotor + two-step gestures + settings section')
