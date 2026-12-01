"""JSON sanitising for the local pipeline.

Python's ``json.dump`` writes bare ``NaN`` / ``Infinity`` by default.  Those tokens are
NOT valid JSON, so a browser fails with
``Failed to execute 'json' on 'Response': Unexpected token 'N'`` and the page renders blank.

Upstream never hit it because its nightly run always had klines for every traded symbol,
so MFE/MAE were always populated.  A partial kline set (e.g. a smoke run that only pulls
2 symbols) leaves ``mae_pct`` empty -> ``NaN`` -> the whole site stops rendering.

``sanitize`` maps NaN / +-Infinity to ``None``; ``dump`` writes with ``allow_nan=False``
so an invalid token can never reach a file again.
"""
import json
import math

__all__ = ['sanitize', 'dump', 'load']


def _scalar(o):
    """Unwrap numpy / pandas 0-d scalars to their Python value."""
    if hasattr(o, 'item') and callable(getattr(o, 'item', None)) and getattr(o, 'shape', ()) == ():
        try:
            o = o.item()
        except Exception:
            pass
    return o


def sanitize(o):
    o = _scalar(o)
    if o is None or isinstance(o, (bool, int, str)):
        return o
    if isinstance(o, float):
        return None if (math.isnan(o) or math.isinf(o)) else o
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [sanitize(v) for v in o]
    return str(o)


def dump(obj, path, **kw):
    kw.setdefault('ensure_ascii', False)
    kw.setdefault('indent', 1)
    kw['allow_nan'] = False
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(sanitize(obj), fh, **kw)


def load(path, default=None):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)
