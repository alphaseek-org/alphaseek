#!/usr/bin/env python3
"""Count explicit source identifiers, never claims."""

import re
import sys


def count_sources(lines):
    identities = set()
    for number, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        row = re.fullmatch(r"(?:Source\s+)?([\w.-]+)(?:\s*:\s*(\S.*))?", line)
        if not row or row[1] == "Source" or not any(c.isalnum() for c in row[1]):
            raise ValueError(f"Invalid source ID or claim on line {number}")
        identities.add(row[1])
    return len(identities)


if __name__ == "__main__":
    try:
        print(count_sources(sys.stdin))
    except ValueError as error:
        sys.exit(str(error))
