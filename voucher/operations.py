"""Operational events use a small explicit set of fields, never user input."""
import json
import sys
from datetime import datetime, timezone

from . import VERSION


def event(name, **fields):
    info = dict(utc=datetime.now(timezone.utc).isoformat(), version=VERSION, event=name, **fields)
    print(json.dumps(info, allow_nan=False), file=sys.stderr, flush=True)
