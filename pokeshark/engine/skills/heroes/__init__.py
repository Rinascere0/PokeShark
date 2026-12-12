"""One module for each hero of the wild kingdom, its skills; every module of this package is imported, so that a
hero is added by adding a file."""

import importlib
import pkgutil

for _module in pkgutil.iter_modules(__path__):
    importlib.import_module(f"{__name__}.{_module.name}")
