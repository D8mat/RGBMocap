"""Display-only material settings, tolerant of older saved character scenes."""
import math


def pair(value, default, low, high):
    try:
        if len(value) != 2: return default
        values = tuple(float(v) for v in value)
        if not all(math.isfinite(v) and low <= v <= high for v in values): return default
        return values
    except (TypeError, ValueError): return default


def settings(batch, override, textured=True):
    override = override if isinstance(override, dict) else {}
    rgba = batch['color']
    color = override.get('color')
    colored = isinstance(color, (list, tuple)) and len(color)==3 and all(
        isinstance(v,(int,float)) and math.isfinite(v) and 0<=v<=1 for v in color)
    if colored: rgba = (*color,rgba[3])
    image = override.get('texture_image',batch['image'])
    if not textured or not override.get('texture_enabled',True): image = None
    return dict(image=image,rgba=rgba,colored=colored,tint=bool(override.get('tint',False)),
                scale=pair(override.get('uv_scale'),(1.,1.),.01,100.),
                offset=pair(override.get('uv_offset'),(0.,0.),-100.,100.))
