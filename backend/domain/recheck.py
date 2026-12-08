"""Re-walk signed keyboard fallbacks on the same kiosk after the start-screen upgrade."""
from core.errors import DomainError
from domain import commands, manifest, revisions


def _voucher_entry(voucher, intent, locale):
    for entry in voucher["snapshot"]:
        if entry["intent"] == intent and entry["locale"] == locale:
            return entry
    return None


def verify(conn, revision, intent, locale, data, actor):
    spec = revisions.get(conn, revision, lock=True)
    if spec["stage"] != "published":
        raise DomainError(409, "Fallback recheck needs a signed kiosk publication")
    commands.detail(conn, revision, intent, locale)
    if data.terminal_ref != spec["kiosk"]:
        raise DomainError(409, "Keyboard fallback must be re-walked on the same kiosk terminal")
    voucher = manifest.detail(conn, revision)
    entry = _voucher_entry(voucher, intent, locale)
    if entry is None or entry["keyboard"] is None:
        raise DomainError(409, "Signed voucher holds no keyboard fallback for this command")
    row = conn.execute(
        "INSERT INTO keyboard_rechecks(revision,intent,locale,screen_path,key_trace,terminal_ref,"
        "reached_intent,checked_by) VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *",
        (revision, intent, locale, data.screen_path, data.key_trace, data.terminal_ref,
         data.reached_intent, actor),
    ).fetchone()
    return {**row, "valid": row["reached_intent"] == intent}


def history(conn, revision):
    revisions.get(conn, revision)
    return conn.execute(
        "SELECT * FROM keyboard_rechecks WHERE revision=%s ORDER BY id", (revision,),
    ).fetchall()


def _latest_rechecks(conn, revision):
    rows = conn.execute(
        "SELECT DISTINCT ON(intent,locale) * FROM keyboard_rechecks WHERE revision=%s "
        "ORDER BY intent,locale,id DESC", (revision,),
    ).fetchall()
    return {(row["intent"], row["locale"]): row for row in rows}


def _fallback_lost(entry, recheck):
    return (
        entry["keyboard"] is not None and recheck is not None
        and recheck["reached_intent"] != entry["intent"]
    )


def _effective_keyboard(entry, recheck):
    if recheck is not None and recheck["reached_intent"] == entry["intent"]:
        return {
            "screen_path": recheck["screen_path"],
            "key_trace": recheck["key_trace"],
            "terminal_ref": recheck["terminal_ref"],
            "verified_by": recheck["checked_by"],
        }
    return entry["keyboard"]


def review(conn, revision):
    voucher = manifest.detail(conn, revision)
    citation = {"revision": voucher["revision"], "checksum": voucher["checksum"]}
    latest = _latest_rechecks(conn, revision)
    items = []
    for entry in voucher["snapshot"]:
        recheck = latest.get((entry["intent"], entry["locale"]))
        lost = _fallback_lost(entry, recheck)
        items.append({
            "intent": entry["intent"],
            "locale": entry["locale"],
            "spoken_text": entry["spoken_text"],
            "mandatory": entry["mandatory"],
            "servable": not lost,
            "keyboard": None if lost else _effective_keyboard(entry, recheck),
            "last_recheck": recheck,
            "citation": None if lost else citation,
        })
    return {
        "revision": voucher["revision"],
        "voucher": {
            "revision": voucher["revision"], "checksum": voucher["checksum"],
            "signed_by": voucher["signed_by"], "signed_at": voucher["signed_at"],
        },
        "commands": items,
    }


def announcement(conn, revision):
    current = review(conn, revision)
    served = [
        {
            "intent": item["intent"], "locale": item["locale"],
            "spoken_text": item["spoken_text"], "mandatory": item["mandatory"],
            "keyboard": item["keyboard"], "citation": item["citation"],
        }
        for item in current["commands"] if item["servable"]
    ]
    return {
        "revision": current["revision"],
        "checksum": current["voucher"]["checksum"],
        "signed_by": current["voucher"]["signed_by"],
        "signed_at": current["voucher"]["signed_at"],
        "commands": served,
    }
