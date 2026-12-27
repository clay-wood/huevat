"""What makes gradients and palettes work as ``cmap=`` and show their colors in notebooks.

Matplotlib looks up every ``cmap`` that isn't one of its own objects by name, in a
dictionary. So a design answers to a name made from its colors, and registers a
Matplotlib colormap under that name the first time it is looked up. Figures then
hold an ordinary Matplotlib colormap. Nothing here imports Matplotlib unless the
program already has.
"""
from dataclasses import fields
import struct
import sys
import zlib

BAD = "#808080"                 # color of missing values, as in the Matplotlib adapter


def png(columns, height=48):
    """A PNG with these colors from left to right, one pixel wide each."""
    row = b"\0"+bytes(round(255*v) for color in columns for v in color)
    chunk = lambda kind, data: struct.pack(">I", len(data))+kind+data+struct.pack(">I", zlib.crc32(kind+data))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR", struct.pack(">IIBBBBB", len(columns), height, 8, 2, 0, 0, 0))
            +chunk(b"IDAT", zlib.compress(row*height))+chunk(b"IEND", b""))


class Plottable:
    """Shared by gradients and palettes. Subclasses give ``_identity``, ``_columns`` and ``_table``."""

    def _key(self):
        key = self.__dict__.get("_cached_key")
        if key is None:
            key = "huevat-"+self._identity()[:20]
            object.__setattr__(self, "_cached_key", key)
        return key

    def __eq__(self, other):
        if isinstance(other, str):          # Matplotlib comparing registered names
            return other == self._key()
        if type(other) is not type(self):
            return NotImplemented
        return all(getattr(self, f.name) == getattr(other, f.name) for f in fields(self))

    def __hash__(self):
        report = getattr(self, "_report", None) or self.report
        if "matplotlib" in sys.modules and report.screen_pass:
            self._register()
        return hash(self._key())

    def _register(self):
        try:
            from matplotlib import colormaps
            from matplotlib.colors import ListedColormap
        except ImportError:                 # Matplotlib is still loading, or broken
            return
        if self._key() not in colormaps:
            colormaps.register(ListedColormap(self._table(), name=self._key()).with_extremes(bad=BAD))

    def _repr_png_(self):
        return png(self._columns())
