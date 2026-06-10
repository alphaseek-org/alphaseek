"""Alphaseek - An Open AI Assistant with Flame 🔥

Main application entry point (legacy wrapper).

This file is kept for backward compatibility.
Use 'alphaseek' command or 'python -m alphaseek.cli' instead.
"""

import sys

from alphaseek.cli import main

if __name__ == "__main__":
    print("Note: 'python main.py' is deprecated. Use 'alphaseek' command instead.")
    print("Running anyway...\n")
    sys.exit(main())
