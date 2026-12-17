"""Alias for the radarsunburst package."""

import radarsunburst as _impl

__all__ = _impl.__all__
__version__ = _impl.__version__


def __getattr__(name):
    return getattr(_impl, name)
