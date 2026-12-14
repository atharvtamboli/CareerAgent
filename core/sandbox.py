"""Resource limits for helper subprocesses (PDF rendering, OCR, parsers).

Document parsers run on untrusted bytes, so a crafted file must not be able to
take the whole container down with it. `limit_child` is a `preexec_fn`: it runs
in the forked child before exec and caps its address space and process count.
RLIMIT_AS is reliable on Linux (the production image); on macOS it is advisory
at best, so failures are ignored rather than blocking local development.
"""

import sys

MAX_MEMORY = 1 << 30  # 1 GiB address space
MAX_PROCESSES = 256  # threads count too on Linux; leave room for OpenMP pools


def limit_child(max_memory: int = MAX_MEMORY, max_processes: int = MAX_PROCESSES):
    """Apply limits to the calling process. Safe to call where limits are unsupported."""
    if sys.platform.startswith("win"):
        return
    try:
        import resource
    except ImportError:  # pragma: no cover
        return
    for name, cap in (("RLIMIT_AS", max_memory), ("RLIMIT_NPROC", max_processes)):
        limit = getattr(resource, name, None)
        if limit is None:
            continue
        try:
            _soft, hard = resource.getrlimit(limit)
            cap = cap if hard == resource.RLIM_INFINITY else min(cap, hard)
            resource.setrlimit(limit, (cap, hard))
        except (ValueError, OSError):
            pass
