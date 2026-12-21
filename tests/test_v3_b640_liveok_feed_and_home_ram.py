"""B640 (owner 21 Dec): [live-ok] read from the Atom feed when the API path gives only the SHA; Home strip shows server RAM."""
import pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
UPD = (ROOT / "ops" / "botking_autoupdate.sh").read_text(encoding="utf-8")


def _parser():
    m = re.search(r"python3 -c '\n(.*?)' \"\$SHA\"", UPD, re.S)
    assert m, "feed parser missing"
    return m.group(1)


def _run(feed, sha):
    return subprocess.run([sys.executable, "-c", _parser(), sha], input=feed, text=True).returncode


FEED = """<feed><entry>
<id>tag:github.com,2008:Grit::Commit/%s</id>
<title>
  B639 [live-ok]: D box holds no vote weight…
</title>
<content type="html">&lt;pre&gt;B639 [live-ok]: D box &amp;#39;x&amp;#39;&lt;/pre&gt;</content>
</entry><entry>
<id>tag:github.com,2008:Grit::Commit/%s</id>
<title>B638: crypto pages</title><content type="html">B638: crypto pages</content>
</entry></feed>""" % ("a" * 40, "b" * 40)


def test_feed_parser_finds_mark():
    assert _run(FEED, "a" * 40) == 0
    assert _run(FEED, "b" * 40) == 2
    assert _run(FEED, "c" * 40) == 1


def test_updater_checks_feed_before_market_wait():
    i_feed = UPD.index("liveok_feed; RC=$?")
    i_wait = UPD.index('status "$SHA" "WAITING_FOR_MARKET_CLOSE"')
    assert i_feed < i_wait
    assert 'echo "$SHA" > "$LIVEOKF"' in UPD[i_feed:i_wait]
    assert "ci-green" in UPD[UPD.index("liveok_feed(){"):i_feed]
    assert subprocess.run(["bash", "-n", str(ROOT / "ops" / "botking_autoupdate.sh")]).returncode == 0


def test_home_strip_shows_server_ram():
    gw = (ROOT / "backend" / "clone_v2_gateway.py").read_text(encoding="utf-8")
    seg = gw[gw.index("def conn_status"):gw.index("def data_age_line")]
    assert 'out["ram"]' in seg and "MemAvailable" in seg
    main = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
    seg = main[main.index("def conn_strip"):main.index("def doctor_home_strip")]
    assert "RAM खाली" in seg and 'cn.get("ram")' in seg
