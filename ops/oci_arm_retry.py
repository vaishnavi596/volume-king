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


def market_pause_left(now=None):
    """B565 (owner 14 Dec): seconds left in the market-hours pause (Mon-Fri 09:10-15:30 IST), else 0.
    The retry does not run then, so its ~60 MB (the oci library) never sits in RAM next to the trading services."""
    if not PAUSE_ON:
        return 0
    d = datetime.fromtimestamp(now if now is not None else time.time(), IST)
    if d.weekday() >= 5:
        return 0
    start = d.replace(hour=9, minute=10, second=0, microsecond=0)
    end = d.replace(hour=15, minute=30, second=0, microsecond=0)
    return int((end - d).total_seconds()) if start <= d < end else 0


if __name__ == "__main__" and market_pause_left():
    if "--once" in sys.argv:
        sys.exit(0)   # timer pass during market hours: nothing loaded, nothing asked
    time.sleep(market_pause_left())

try:
    import oci
except ImportError:
    print("pip3 install --user oci   (then run again)")
    sys.exit(2)

AD = "jgEo:AP-MUMBAI-1-AD-1"
SHAPE = "VM.Standard.A1.Flex"


def log(*a):
    print(time.strftime("%d %b %H:%M:%S"), *a, flush=True)
    try:   # B552: the latest result only (overwritten every pass) - the app shows it as one caption line
        tmp = os.path.expanduser("~/arm-last.json.tmp")
        with open(tmp, "w") as f:
            json.dump({"at": int(time.time()), "msg": " ".join(str(x) for x in a)[:140]}, f)
        os.replace(tmp, os.path.expanduser("~/arm-last.json"))
    except OSError:
        pass


def main():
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
        print("no Oracle Linux image found for", SHAPE)
        return 3
    image = imgs[0]
    subs = [s for s in vn.list_subnets(comp).data if not s.prohibit_public_ip_on_vnic and s.lifecycle_state == "AVAILABLE"]
    if not subs:
        print("no public subnet found")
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
                log("CREATED", inst.id, "-", ocpus, "OCPU", mem, "GB")
                with open(os.path.expanduser("~/arm-created.json"), "w") as f:
                    json.dump({"id": inst.id, "ocpus": ocpus, "mem": mem, "at": int(time.time())}, f)
                return 0
            except oci.exceptions.ServiceError as e:
                why = (e.message or "")[:90]
                if e.status == 500 or "capacity" in why.lower():
                    log("try", n, "- no capacity (%gx%g)" % (ocpus, mem))
                elif e.status == 429:
                    log("try", n, "- too many requests, waiting longer")
                    if a.once: return 0
                    time.sleep(300)
                else:
                    log("try", n, "- error", e.status, why)
                    if e.status in (400, 401, 403, 404):
                        return 4
            except Exception as e:   # network blips
                log("try", n, "-", type(e).__name__)
            time.sleep(2 if a.once else a.every)
        if a.once:
            return 0


if __name__ == "__main__":
    sys.exit(main())
