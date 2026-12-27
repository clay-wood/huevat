"""Open the studio, a page for designing a map by hand, and put your data in its preview.

The page is ``data/studio.html``. It needs neither a server nor the internet, so opening
it means giving the file to a browser. The Julia package holds the same page.
"""
import base64
import json
from pathlib import Path
import tempfile
import webbrowser

PAGE = Path(__file__).with_name("data")/"studio.html"
PLACE = '<script id="given" type="application/json">null</script>'
LARGEST = 1200                  # rows or columns shown; longer data are thinned out


def _packed(data, limits, error, unit, name):
    try:
        import numpy as np
    except ImportError:
        raise ImportError("Showing your data needs NumPy. Install huevat[design]") from None
    from .gradients import _finite
    values = np.ma.filled(np.ma.asarray(data, dtype=float), np.nan)
    if values.ndim != 2 or min(values.shape) < 2:
        raise ValueError("data must be a two-dimensional array of numbers")
    skip = -(-max(values.shape)//LARGEST)
    values = values[::skip, ::skip]
    valid = np.isfinite(values)
    if not valid.any():
        raise ValueError("data has no finite values")
    low, high = float(values[valid].min()), float(values[valid].max())
    if low == high:
        low, high = low-1, high+1
    if limits is not None:
        try:
            limits = [float(_finite(v, "limits")) for v in limits]
        except TypeError:
            raise ValueError("limits must be two numbers, such as (270, 310)") from None
        if len(limits) != 2 or not limits[0] < limits[1]:
            raise ValueError("limits must be two numbers, from low to high")
    if error is not None and not _finite(error, "error") > 0:
        raise ValueError("error must be positive")
    # 16-bit steps between the lowest and highest value; 65535 stands for a missing one.
    steps = np.full(values.shape, 65535, "<u2")
    steps[valid] = np.rint((values[valid]-low)/(high-low)*65534)
    return {"width": values.shape[1], "height": values.shape[0], "low": low, "high": high, "skip": skip,
            "values": base64.b64encode(steps.tobytes()).decode("ascii"), "limits": limits,
            "error": None if error is None else float(error), "unit": str(unit), "name": str(name)}


def studio(data=None, *, limits=None, error=None, unit="", name="Your data", path=None):
    page = PAGE
    if data is not None:
        given = json.dumps(_packed(data, limits, error, unit, name)).replace("<", "\\u003c")
        text = PAGE.read_text(encoding="utf-8").replace(PLACE, PLACE.replace("null", given), 1)
    elif limits is not None or error is not None or unit:
        raise ValueError("limits, error and unit describe your data. Supply data too")
    elif path is not None:
        text = PAGE.read_text(encoding="utf-8")
    if path is not None:
        page = Path(path)
        if page.suffix.lower() not in (".html", ".htm"):
            raise ValueError("path must end in .html")
    elif data is not None:
        page = Path(tempfile.mkdtemp(prefix="huevat-"))/"studio.html"
    if page != PAGE:
        page.write_text(text, encoding="utf-8", newline="\n")
    if path is None:
        webbrowser.open(page.resolve().as_uri())
    return page
