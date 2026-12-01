"""The four families of tasks. Each `build(seed)` returns documents and tasks with answer keys."""

from . import handbook, invoices, physio, sources

FAMILIES = (handbook, invoices, sources, physio)
