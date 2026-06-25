#!/usr/bin/env python3
"""Debug: Überprüfe load_db und database Modul"""

import sys
import importlib

# Force reload of modules
if 'utils.database' in sys.modules:
    del sys.modules['utils.database']

from utils import database

# Check the code
import inspect
source = inspect.getsource(database.save_events)
print("Current save_events function:")
print("-" * 60)
# Print first 300 chars
print(source[:500])
print("...")
