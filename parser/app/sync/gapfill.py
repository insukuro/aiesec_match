from __future__ import annotations

import logging
from collections import Counter

from ..client import AiesecClient, NotSupported
from .ingest import Ingestor

log = logging.getLogger("aiesec.sync.gapfill")


def gap_fill(
    client: AiesecClient, ingestor: Ingestor, ids: set[int],
    stats: Counter, full_run,
) -> None:
    if len(ids) <= ingestor.settings.gap_fill_max:
        try:
            rows = [raw for oid in ids if (raw := client.get_opportunity(oid))]
            with ingestor.Session() as s:
                ingestor.ingest_page(s, rows, "gap_fill", stats, set(), full=True)
            stats["gap_fill"] = "by_id"
            return
        except NotSupported:
            log.warning("opportunity(id) недоступен — догружаю полным проходом")
    stats["gap_fill"] = "full_scan"
    full_run(stats)
