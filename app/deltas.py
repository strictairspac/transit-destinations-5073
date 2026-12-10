from app.errors import Conflict
from app.inventory import change_number
from app.jsoncodec import integer
from app.releases import active, get_release


def _edition(db, generation):
    # A sign-off names one edition. Every page of that sign-off reports against the same release,
    # even when the live roster is switched between pages.
    if generation is None:
        return active(db)
    return get_release(db, generation)


def _on_roster(row, onboard):
    # The marker is per station: it asks whether the edition this slip names already carries the
    # station as of that change. A live change is onboard once the edition holds that version or a
    # later one; a withdrawal is onboard once the station has left the roster, or a later
    # registration has superseded the withdrawal. Later changes never make an earlier one pending.
    if row["withdrawn"]:
        return onboard is None or onboard > row["sequence"]
    return onboard is not None and onboard >= row["sequence"]


def changes_page(db, after, ceiling=None, limit=25, generation=None):
    cursor = integer(after, "after")
    limit = integer(limit, "limit", 1, 100)
    head = change_number(db)
    ceiling = head if ceiling is None else integer(ceiling, "ceiling")
    if cursor > ceiling or ceiling > head:
        raise Conflict("Change cursor does not belong to this draft")
    edition = _edition(db, generation)
    # Resolve the roster and the page in one read: COALESCE pins the named edition, or falls back
    # to the live one when the sign-off carries no edition.
    events = db.execute(
        "SELECT c.change_no, c.document_id, c.sequence, c.withdrawn, r.sequence AS onboard "
        "FROM changes AS c LEFT JOIN release_documents AS r "
        "ON r.generation=COALESCE(?, (SELECT generation FROM live)) AND r.document_id=c.document_id "
        "WHERE c.change_no>? AND c.change_no<=? ORDER BY c.change_no LIMIT ?",
        (edition["generation"] if edition else None, cursor, ceiling, limit + 1),
    ).fetchall()
    page = [{"change": row["change_no"], "id": row["document_id"], "sequence": row["sequence"],
             "withdrawn": bool(row["withdrawn"]), "after_publication": not _on_roster(row, row["onboard"])}
            for row in events[:limit]]
    return {"changes": page, "after": page[-1]["change"] if page else cursor,
            "ceiling": ceiling, "has_more": len(events) > limit,
            "published_generation": edition["generation"] if edition else 0}
