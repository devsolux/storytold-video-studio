"""Compatibility shim that keeps ``python -m backlot`` working in a checkout.

Backlot itself lives in :mod:`storytold_video.backlot`. This folder only holds
the documented entry point; install the package first (``make install`` or
``pip install -e .``). Installed copies also run ``python -m storytold_video.backlot``
or ``storytold-backlot``.
"""
