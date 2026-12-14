"""Run once after freeze. Use fresh checkpoints for each study."""

import sys
from base import rows
from study import main
from semantic import main as language

if "pilot" in sys.argv:
    main("pilot")
else:
    pilot = rows("pilot")
    assert len(pilot) == 10 and all(r["preserved"] for r in pilot)
    assert sum(r["wall"] for r in pilot) / 1e9 * 60 < 16500
    main("final")
    language()
