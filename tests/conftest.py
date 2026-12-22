"""B474: older engine tests assume the target closes the trade; the target-review rule has its own test file (it switches the rule on)."""
import os

os.environ.setdefault("BOTKING_TARGET_REVIEW", "0")
os.environ.setdefault("BOTKING_STOP_CAP_R", "0")   # B483: old stop geometry for the old tests; the cap has its own test
os.environ.setdefault("BOTKING_B484", "0")   # B484: old tests assume the old exits / entries; B484 has its own test file (it switches the rules on)
os.environ.setdefault("BOTKING_SIG_LIMIT", "0")   # B651: old tests assume immediate entries; the signal-minus-Rs2 order has its own test file (it switches the rule on)
os.environ.setdefault("BOTKING_PLAIN_EXITS", "0")   # B652: old tests keep the mid-trade exits; test_v3_b652 switches the plain mode on
os.environ.setdefault("BOTKING_SIMPLE_STOP_PCT", "5")   # B652: old tests assume the 5%/5% simple levels
os.environ.setdefault("BOTKING_NO_DEEP_WAIT", "0")   # B658: old tests keep the advisor pull-back wait; test_v3_b658 checks the new default
os.environ.setdefault("BOTKING_DIR_RECENT", "1")   # B658: old tests keep the re-entry block
