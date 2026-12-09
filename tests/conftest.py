"""B474: older engine tests assume the target closes the trade; the target-review rule has its own test file (it switches the rule on)."""
import os

os.environ.setdefault("BOTKING_TARGET_REVIEW", "0")
os.environ.setdefault("BOTKING_STOP_CAP_R", "0")   # B483: old stop geometry for the old tests; the cap has its own test
