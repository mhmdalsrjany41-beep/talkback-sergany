"""Builds stock TalkBack with only the packaging edits.

This is the bisect build. It answers one question: does the fork packaging (the rename, the
version code, the signing, Arabic and English resources) install and start on a phone, with none
of the feature code in the way. If it runs and the feature build does not, the fault is in a
feature. If it does not run, the fault is in how the fork is packaged, and no feature change can
fix it.
"""

import importlib.util
import pathlib

root = pathlib.Path('src')
here = pathlib.Path(__file__).resolve().parent

spec = importlib.util.spec_from_file_location('fork_packaging', here / 'packaging.py')
packaging = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packaging)
packaging.apply(root)

# This build exists to report why the service will not start, so it also records crashes.
diag_spec = importlib.util.spec_from_file_location('fork_diagnostics', here / 'diagnostics.py')
diagnostics = importlib.util.module_from_spec(diag_spec)
diag_spec.loader.exec_module(diagnostics)
diagnostics.apply(root, here)

print('patched: packaging and crash recording, no feature code')
