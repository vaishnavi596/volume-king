#!/usr/bin/env python3
"""B464: keeps asking Oracle for a free Ampere A1 machine until one is created (the free pool is often full: "Out of capacity").
Runs on the always-on server; stops by itself after success. Python 3.6+ and `pip install --user oci`.

Usage:  python3 oci_arm_retry.py --config ~/.oci/config --ssh-pub ~/arm_key.pub [--ocpus 1 --mem 6] [--every 180]
Only the free-tier shapes below are ever requested (never more than 4 OCPU / 24 GB in total). Never prints keys.
"""
import argparse
import json
import os
import sys
import time

from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
PAUSE_ON = os.environ.get("BOTKING_ARM_MARKET_PAUSE", "1") != "0"


CALENDARS = ("/home/opc/botking-clone-v2-runtime", os.path.join(os.path.dirname(os.path.abspath(globals().get("__file__") or ".")), "..", "src"))


def day_off(d):
    """B702: weekend or a listed NSE holiday, from the server's one list (v3_equity_session_calendar); without the list only weekends."""
    if d.weekday() >= 5:
        return True
    for path in CALENDARS:
        if os.path.isfile(os.path.join(path, "v3_equity_session_calendar.py")):
            sys.path.insert(0, path)
            try:
                from v3_equity_session_calendar import nse_day_off
                return bool(nse_day_off(d))
            except Exception:
                return False
            finally:
                sys.path.remove(path)
    return False


def market_pause_left(now=None):
    """B565 (owner 14 Dec): seconds left in the market-hours pause (Mon-Fri 09:10-15:30 IST), else 0.
    The retry does not run then, so its ~60 MB (the oci library) never sits in RAM next to the trading services."""
    if not PAUSE_ON:
        return 0
    d = datetime.fromtimestamp(now if now is not None else time.time(), IST)
    if day_off(d):
        return 0
    start = d.replace(hour=9, minute=10, second=0, microsecond=0)
    end = d.replace(hour=15, minute=30, second=0, microsecond=0)
    return int((end - d).total_seconds()) if start <= d < end else 0


if __name__ == "__main__" and market_pause_left():
    if "--once" in sys.argv:
        sys.exit(0)   # timer pass during market hours: nothing loaded, nothing asked
    time.sleep(market_pause_left())

MADE = os.path.expanduser("~/arm-created.json")
LAST = os.path.expanduser("~/arm-last.json")
STATS = os.path.expanduser("~/arm-stats.json")
if __name__ == "__main__" and os.path.exists(MADE):
    # B671: the machine exists - never ask for a second one (a timer pass had no such stop; on a paid account a second machine could cost money)
    sys.exit(0)

try:
    import oci
except ImportError:
    print("pip3 install --user oci   (then run again)")
    sys.exit(2)

AD = "jgEo:AP-MUMBAI-1-AD-1"
SHAPE = "VM.Standard.A1.Flex"


def _save(path, d):
    try:
        with open(path + ".tmp", "w") as f:
            json.dump(d, f)
        os.replace(path + ".tmp", path)
    except OSError:
        pass


def count(kind, now=None):
    """B671: tries per hour by answer (cap = no capacity, busy = 429, auth = 400/401/403/404, err = other, net = no connection, made), last 8 days."""
    now = int(time.time() if now is None else now)
    try:
        with open(STATS) as f:
            d = json.load(f)
        hours = dict(d.get("h") or {})
    except (OSError, ValueError, AttributeError, TypeError):
        d, hours = {}, {}
    key = str(now // 3600)
    row = dict(hours.get(key) or {})
    row[kind] = int(row.get(kind) or 0) + 1
    hours[key] = row
    hours = {k: v for k, v in hours.items() if int(k) > now // 3600 - 192}
    first = d.get("bad_since")
    today = datetime.fromtimestamp(now, IST).date().isoformat()   # B680: today's tries for the Home caption (the hour rows are UTC hours, IST midnight falls inside one)
    day = d.get("day") if isinstance(d.get("day"), list) and len(d["day"]) == 2 and d["day"][0] == today else [today, 0]
    _save(STATS, {"h": hours, "bad_since": None if kind in ("cap", "made") else (first or now), "day": [today, int(day[1]) + 1]})


def log(*a, **k):
    print(time.strftime("%d %b %H:%M:%S"), *a, flush=True)
    kind = k.get("kind")
    d = {"at": int(time.time()), "msg": " ".join(str(x) for x in a)[:140]}
    if kind:
        d["kind"] = kind
        count(kind)
    _save(LAST, d)   # B552: the latest result only (overwritten every pass)


def fail_kind(status):
    return "busy" if status == 429 else "auth" if status in (400, 401, 403, 404) else "err"


def made(iid, ocpus, mem):
    _save(MADE, {"id": iid, "ocpus": ocpus, "mem": mem, "at": int(time.time())})
    log("CREATED", iid, "-", ocpus, "OCPU", mem, "GB", kind="made")


def main():
    """One run; anything that breaks before the ask (keys, network, image list) is written down too - before B671 it only left a traceback."""
    try:
        return run()
    except oci.exceptions.ServiceError as e:
        log("setup - error", e.status, (e.message or "")[:90], kind=fail_kind(e.status))
        return 4
    except Exception as e:
        log("setup -", type(e).__name__, kind="net" if "onnect" in type(e).__name__ or "imeout" in type(e).__name__ else "err")
        return 5


def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.expanduser("~/.oci/config"))
    ap.add_argument("--ssh-pub", required=True)
    ap.add_argument("--ocpus", type=float, default=1)
    ap.add_argument("--mem", type=float, default=6)
    ap.add_argument("--boot-gb", type=int, default=50)
    ap.add_argument("--every", type=int, default=180)
    ap.add_argument("--once", action="store_true", help="one pass only (for a systemd timer: no process stays in memory)")
    ap.add_argument("--name", default="botking-arm")
    a = ap.parse_args()
    if a.ocpus > 2 or a.mem > 12:
        print("refusing: this script never asks for more than 2 OCPU / 12 GB")
        return 2
    cfg = oci.config.from_file(a.config)
    comp = cfg["tenancy"]
    cc = oci.core.ComputeClient(cfg)
    vn = oci.core.VirtualNetworkClient(cfg)
    ssh = open(a.ssh_pub).read().strip()
    imgs = cc.list_images(comp, operating_system="Oracle Linux", shape=SHAPE, sort_by="TIMECREATED", sort_order="DESC").data
    imgs = [i for i in imgs if str(i.operating_system_version).startswith("9")] or imgs
    if not imgs:
        log("no Oracle Linux image found for", SHAPE, kind="err")
        return 3
    image = imgs[0]
    mine = [i for i in cc.list_instances(comp, display_name=a.name).data if i.lifecycle_state not in ("TERMINATED", "TERMINATING")]
    if mine:   # B671: an earlier ask went through although its answer never came back (timeout) - write it down, do not ask again
        sc = getattr(mine[0], "shape_config", None)
        made(mine[0].id, getattr(sc, "ocpus", None), getattr(sc, "memory_in_gbs", None))
        return 0
    subs = [s for s in vn.list_subnets(comp).data if not s.prohibit_public_ip_on_vnic and s.lifecycle_state == "AVAILABLE"]
    if not subs:
        log("no public subnet found", kind="err")
        return 3
    sub = subs[0]
    log("image:", image.display_name, "| subnet:", sub.display_name, "| shape:", a.ocpus, "OCPU /", a.mem, "GB")
    sizes = [(a.ocpus, a.mem)]
    if a.mem > 2 * a.ocpus:
        sizes.append((a.ocpus, max(2 * a.ocpus, a.mem / 2.0)))   # a smaller memory ask is easier to place
    n = 0
    if a.once and len(sizes) > 1:   # B476: one request per pass (two in a row drew HTTP 429); the passes alternate between the sizes
        sizes = [sizes[(int(time.time()) // max(60, a.every)) % len(sizes)]]
    while True:
        if not a.once and market_pause_left():
            time.sleep(market_pause_left())
        for ocpus, mem in sizes:
            n += 1
            det = oci.core.models.LaunchInstanceDetails(
                availability_domain=AD, compartment_id=comp, display_name=a.name, shape=SHAPE,
                shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(ocpus=ocpus, memory_in_gbs=mem),
                source_details=oci.core.models.InstanceSourceViaImageDetails(image_id=image.id, boot_volume_size_in_gbs=a.boot_gb),
                create_vnic_details=oci.core.models.CreateVnicDetails(subnet_id=sub.id, assign_public_ip=True),
                metadata={"ssh_authorized_keys": ssh})
            try:
                inst = cc.launch_instance(det).data
                made(inst.id, ocpus, mem)
                return 0
            except oci.exceptions.ServiceError as e:
                why = (e.message or "")[:90]
                if e.status == 500 or "capacity" in why.lower():
                    log("try", n, "- no capacity (%gx%g)" % (ocpus, mem), kind="cap")
                elif e.status == 429:
                    log("try", n, "- too many requests, waiting longer", kind="busy")
                    if a.once: return 0
                    time.sleep(300)
                else:
                    log("try", n, "- error", e.status, why, kind=fail_kind(e.status))
                    if e.status in (400, 401, 403, 404):
                        return 4
            except Exception as e:   # network blips
                log("try", n, "-", type(e).__name__, kind="net")
            time.sleep(2 if a.once else a.every)
        if a.once:
            return 0


if __name__ == "__main__":
    sys.exit(main())
