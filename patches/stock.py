"""Builds stock TalkBack with only the packaging edits and the crash recorder.

This is the bisect build. It answers one question: does the fork packaging (the rename, the
version code, the signing, Arabic and English resources) install and start on a phone, with none
of the feature code in the way. If it runs and the feature build does not, the fault is in a
feature. If it does not run, the fault is in how the fork is packaged, and no feature change can
fix it.

The crash recorder is not a feature. Without it a build that will not start says nothing at all,
which is how the stock builds so far were wasted.
"""

import importlib.util
import pathlib

root = pathlib.Path('src')
here = pathlib.Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


load('fork_packaging', here / 'packaging.py').apply(root)
load('fork_diagnostics', here / 'diagnostics.py').apply(root, here.parent)

print('patched: packaging and the crash recorder, no feature code')
