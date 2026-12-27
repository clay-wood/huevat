"""Read the package's JSON resources without optional dependencies."""
from functools import lru_cache
from importlib.resources import files
import json


@lru_cache(maxsize=None)
def load_data(name):
    """Parsed once and shared, so callers must not change the result."""
    return json.loads(files("huevat").joinpath("data", name).read_text(encoding="utf-8"))


STORED = "Checked when the package was built. Repeat the checks with huevat.check or tools/verify.py."


def stored_report(facts):
    """Report of a design whose full checks were run when the package was built."""
    return {"screen_pass": True, "outcome": "passed", "profile_version": "h1-screening-v1", "evidence": STORED, **facts}
