"""B642 (owner 21 Dec): a failed server read ({"ok": False}) must not replace the last good Home data (page jumped to +₹0 / empty boards)."""
import asyncio, pathlib, re

MAIN = (pathlib.Path(__file__).resolve().parents[1] / "src" / "main.py").read_text(encoding="utf-8")


def test_no_failed_read_overwrites_cache():
    assert not re.search(r"await desk_fetch\([^)]*\) or desk_cache\.get\(", MAIN)
    assert '_fc=await desk_keep("paper_cards")' in MAIN
    assert 'desk_cache["book"]=await desk_keep("paper_book") or desk_cache.get("book")' in MAIN
    assert 'table=await desk_keep("server_scanner")' in MAIN


def test_desk_keep_drops_failed_answers():
    seg = MAIN[MAIN.index("    async def desk_keep(kind,*args):"):MAIN.index("    def closed_tile(")]
    body = "\n".join(l[4:] for l in seg.splitlines())
    ns = {}

    async def desk_fetch(kind, *a):
        return {"fail": {"ok": False, "reason": "TIMEOUT"}, "good": {"ok": True, "orders": [1]}, "none": None}[kind]
    ns["desk_fetch"] = desk_fetch
    exec(body, ns)
    run = lambda k: asyncio.run(ns["desk_keep"](k))
    assert run("fail") is None and run("none") is None
    assert run("good") == {"ok": True, "orders": [1]}
