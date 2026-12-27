"""Matplotlib-native colormaps, cycles and explicit data normalization."""
import math

from ._common import checked,labels,bounds,edges,approximate,source_name,palette_evidence,settings
from ..gradients import Gradient,Palette,QualityReport,_finite


def _colors():
    try:from matplotlib import colors
    except ImportError:raise ImportError('Install huevat[matplotlib] for this adapter') from None
    return colors


_AUDITED={}  # the audit takes about a second, so keep its result per source and settings


def _audited(source,name,tolerance,samples,max_samples):
    key=(source.to_recipe()['sha256'],name,tolerance,samples,max_samples)
    if key not in _AUDITED:
        colors=_colors()
        result=approximate(source,lambda p,c,n:colors.ListedColormap(c,name=name),
                           lambda c,t:c(float(t))[:3],'matplotlib',tolerance=tolerance,samples=samples,max_samples=max_samples)
        if len(_AUDITED)>=64:_AUDITED.clear()
        _AUDITED[key]=result
    return _AUDITED[key]


def colormap(source,*,name=None,tolerance=.002,samples=1025,max_samples=16385,bad='#808080',under=None,over=None):
    checked(source,Palette if isinstance(source,Palette) else Gradient)
    if not isinstance(source,Palette):settings(source,tolerance,samples,max_samples)
    if name is not None and (not isinstance(name,str) or not name):raise ValueError('name must be a nonempty string')
    colors=_colors()
    if isinstance(source,Palette):
        checked(source,Palette)
        cmap=colors.ListedColormap(source.colors,name=name or 'huevat-discrete')
        cmap.huevat_report=QualityReport(palette_evidence(source,'matplotlib'))
    else:
        checked(source,Gradient)
        # with_extremes below copies the cached map, so callers may modify theirs.
        cmap=_audited(source,source_name(source,name),tolerance,samples,max_samples)
    report=cmap.huevat_report.to_dict()
    cmap=cmap.with_extremes(bad=bad,under=under,over=over)
    report.update(missing_rgba=list(cmap.get_bad()),under_rgba=list(cmap.get_under()),over_rgba=list(cmap.get_over()))
    cmap.huevat_report=QualityReport(report)
    return cmap


def cycle(palette,*,markers=None,linestyles=None):
    checked(palette,Palette)
    try:from cycler import cycler
    except ImportError:raise ImportError('Install huevat[matplotlib] for property cycles') from None
    result=cycler(color=list(palette.colors))
    for values,key in ((markers,'marker'),(linestyles,'linestyle')):
        if values is not None:
            if not isinstance(values,(list,tuple)) or len(values)!=len(palette):raise ValueError(f'Supply one {key} per color')
            result+=cycler(**{key:list(values)})
    return result


def color_map(palette,names):return labels(palette,names)


def normalizer(vmin,vmax,*,center=None,clip=False):
    bounds(vmin,vmax,center)
    if not isinstance(clip,bool):raise ValueError('clip must be boolean')
    colors=_colors()
    if center is not None:
        if clip:raise ValueError('Centered normalization uses explicit under/over colors; clip=True is not supported')
        return colors.TwoSlopeNorm(center,vmin=vmin,vmax=vmax)
    return colors.Normalize(vmin=vmin,vmax=vmax,clip=clip)


def phase_normalizer(*,center=0.,period=2*math.pi):
    """Wrap any angle onto one period around center, for a cyclic colormap.

    The default covers -pi to pi. Use period=360 for degrees. Draw images with
    interpolation="nearest": averaging angles across the wrap gives false colors.
    """
    _finite(center,'center')
    if _finite(period,'period')<=0:raise ValueError('period must be positive')
    _colors()
    from ._phase_norm import PhaseNorm
    return PhaseNorm(center-period/2,center+period/2)


def boundary_normalizer(palette,boundaries):
    boundaries=edges(palette,boundaries)
    return _colors().BoundaryNorm(boundaries,len(palette),clip=False)


def register(cmap,*,name=None):
    import matplotlib as mpl
    # Never replace somebody else's registration implicitly.
    key=cmap.name if name is None else name
    if key in mpl.colormaps:raise ValueError(f'A colormap named {key!r} is already registered')
    mpl.colormaps.register(cmap,name=name,force=False)


def register_named(prefix='huevat.'):
    """Register the named gradients, so cmap="huevat.ember" works; returns the names.

    Suffixes follow huevat.gradient: _d is dark, _r is reversed, _d_r is both.
    Creative and wild maps have no _d version.
    Calling it again is harmless. Names already registered are left alone.
    """
    import matplotlib as mpl
    from ..catalog import gradient,variants
    colors=_colors();names=[]
    for variant in variants():
        source=checked(gradient(variant),Gradient)
        table=[source.at(i/1024) for i in range(1025)]
        for end,values in (('',table),('_r',table[::-1])):
            name=prefix+variant+end
            names.append(name)
            if name not in mpl.colormaps:
                mpl.colormaps.register(colors.ListedColormap(values,name=name).with_extremes(bad='#808080'))
    return tuple(names)
