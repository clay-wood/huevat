"""Write designs to a file that the Huevat Julia package reads.

The Julia package lives in the repository's ``julia`` folder and works with
Plots.jl and Makie.jl. Neither side needs the other language installed.
"""
import json
import re
from pathlib import Path

from ._common import approximate,checked,interpolate
from ..gradients import Gradient,Palette,QualityError
from ..space import to_hex

FORMAT='huevat-julia-v1'
_NAME=re.compile(r'[A-Za-z][A-Za-z0-9_]*')


class _Stops:
    def __init__(self,positions,colors):
        # Round before the audit, so that it measures the numbers in the file.
        self.positions=positions
        self.colors=tuple(tuple(round(v,5) for v in c) for c in colors)


def _most(gradient):
    from ..binning import most_bins
    try:return most_bins(gradient)
    except (ImportError,QualityError):return None     # Julia then assumes a count that is usually safe


def _entry(name,source,tolerance):
    if not isinstance(name,str) or not _NAME.fullmatch(name):
        raise ValueError(f'{name!r} must start with a letter and use only letters, digits and _')
    if name.endswith('_r'):raise ValueError(f'{name!r} must not end in _r, which means reversed in Julia')
    checked(source,Palette if isinstance(source,Palette) else Gradient)
    if isinstance(source,Palette):
        kind,colors='categorical',source.rgb
        colors=[[round(v,5) for v in c] for c in colors]
    else:
        stops=approximate(source,lambda p,c,n:_Stops(p,c),lambda s,t:interpolate(s.positions,s.colors,t),
                          'julia',tolerance=tolerance,samples=257,max_samples=4097)
        kind,colors=source.family,[list(c) for c in stops.colors]
    report=source.report
    background=report.get('background') if isinstance(source,Palette) else source.background
    lines=[f'[maps.{name}]',f'kind = "{kind}"']
    if background is not None:
        lines.append(f'background = "{background if isinstance(background,str) else to_hex(tuple(background))}"')
    if 'color_vision_safe' in report:
        lines.append(f'color_vision_safe = {str(report["color_vision_safe"]).lower()}')
    most=None if isinstance(source,Palette) else _most(source)
    if most is not None:lines.append(f'most_bins = {most}')
    missed=[f"{w['check']} ({', '.join(w['conditions'])})" for w in report.get('color_vision_warnings',())]
    if missed:lines.append('color_vision_warnings = '+json.dumps(missed))
    lines+=['colors = [',*(f'  {json.dumps(c)},' for c in colors),']']
    return '\n'.join(lines)


def write(path,designs,*,tolerance=.002):
    """Write ``{"name": gradient or palette}`` to a TOML file and return its path.

    Read it in Julia with ``Huevat.load("maps.toml")``. Gradients are stored as
    enough colors to stay within ``tolerance`` (Oklab) under linear interpolation.
    """
    if not isinstance(designs,dict) or not designs:raise ValueError('Supply a nonempty dict of names to designs')
    from .. import __version__
    entries=[_entry(name,source,tolerance) for name,source in designs.items()]
    path=Path(path)
    path.write_text('\n\n'.join([f'format = "{FORMAT}"\ncreated_with = "huevat {__version__}"',*entries])+'\n',
                    encoding='utf-8',newline='\n')
    return path
