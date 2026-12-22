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
    '    if (selectedListType == null && TextUtils.isEmpty(searchKeyword)) {\n'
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

print('patched: packaging + feature 1 (list browsing)')
