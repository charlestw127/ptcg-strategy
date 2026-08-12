"""Faithfully verify a submission tarball the way Kaggle's ladder loads it.

Kaggle execs main.py in a bare namespace (no ``__file__``) after appending the
agent dir to sys.path, then takes the last callable. This reproduces that exactly
by:
  * extracting the tarball to a temp dir,
  * running a driver there as an ISOLATED subprocess (cwd = bundle, repo root NOT
    on sys.path / PYTHONPATH), so only the bundled ptcglib/ and cg/ are visible,
  * loading main.py via kaggle_environments' own ``get_last_callable``,
  * checking the deck-selection step returns 60 ids, and
  * playing a full game and asserting the statuses are DONE (not ERROR/TIMEOUT).

Usage:
    python verify_submission.py submission.tar.gz
    python verify_submission.py submission.tar.gz --opponent random
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tarfile
import tempfile

DRIVER = r'''
import os, sys, json, random, warnings, logging, traceback
warnings.filterwarnings("ignore"); logging.disable(logging.CRITICAL)

OPP = sys.argv[1] if len(sys.argv) > 1 else "self"
HERE = os.getcwd()

# Sanity: confirm the bundle is self-contained and repo root is NOT leaking in.
assert os.path.exists(os.path.join(HERE, "main.py")), "no main.py in bundle"
assert os.path.isdir(os.path.join(HERE, "ptcglib")), "no ptcglib/ in bundle"
assert os.path.isdir(os.path.join(HERE, "cg")), "no cg/ in bundle"

import kaggle_environments.agent as A
from kaggle_environments import make

main_path = os.path.abspath("main.py")
raw = open(main_path, encoding="utf-8").read()

# 1) Load EXACTLY like the ladder (exec without __file__, append agent dir).
try:
    fn = A.get_last_callable(raw, path=main_path)
except Exception as e:
    print("LOAD_FAIL:", repr(e))
    traceback.print_exc()
    sys.exit(2)
print("LOAD_OK: agent callable =", getattr(fn, "__name__", type(fn).__name__))

# Confirm ptcglib/cg were imported FROM THE BUNDLE, not elsewhere.
import ptcglib, cg
print("ptcglib from:", os.path.dirname(ptcglib.__file__))
print("cg from:     ", os.path.dirname(cg.__file__))

# 2) Deck-selection step must return 60 ids.
deck_sel = fn({"select": None})
assert isinstance(deck_sel, list) and len(deck_sel) == 60, f"deck step returned {deck_sel!r}"
print("DECK_OK: 60 ids")

deck = [int(x) for x in open("deck.csv", encoding="utf-8") if x.strip()]

def rnd(o):
    if o.get("select") is None:
        return deck
    s = o["select"]; n = len(s["option"]); mx = s.get("maxCount", 1)
    return random.sample(range(n), min(mx, n)) if n > 0 else []

# 3) Full game. self = agent vs itself (Kaggle's validation game); random = vs a
#    random opponent (used for the search agent to avoid the local single-process
#    shared search-handle artifact — on Kaggle the two sides are separate procs).
opp = fn if OPP == "self" else rnd
env = make("cabt", configuration={"decks": [deck, deck]})
env.run([fn, opp])
st0 = env.state[0]["status"]; st1 = env.state[1]["status"]
r0 = env.state[0]["reward"]; r1 = env.state[1]["reward"]
print(f"GAME: statuses=({st0},{st1}) rewards=({r0},{r1}) steps={len(env.steps)}")
if st0 == "ERROR" or st1 == "ERROR" or r0 is None or r1 is None:
    # surface the agent stderr from the failing step
    for i in (0, 1):
        last = env.steps[-1][i]
        if last.get("status") == "ERROR":
            print("ERR_DETAIL[", i, "]:", json.dumps(last.get("observation", {}))[:200])
    print("RESULT: FAIL")
    sys.exit(3)
print("RESULT: PASS")
'''


def verify(tarball, opponent):
    if not os.path.exists(tarball):
        print(f"[skip] {tarball} not found")
        return False
    tmp = tempfile.mkdtemp(prefix="verify_")
    with tarfile.open(tarball) as t:
        t.extractall(tmp)
    # bundle files may be at tmp root (./main.py) — find main.py
    root = tmp
    if not os.path.exists(os.path.join(root, "main.py")):
        for d, _, fs in os.walk(tmp):
            if "main.py" in fs:
                root = d
                break
    with open(os.path.join(root, "_driver.py"), "w", encoding="utf-8") as f:
        f.write(DRIVER)

    env = dict(os.environ)
    env["PYTHONPATH"] = ""          # do NOT leak the repo root
    env["PYTHONUTF8"] = "1"
    env["PYTHONWARNINGS"] = "ignore"
    print(f"\n===== verifying {tarball}  (opponent={opponent}) =====")
    proc = subprocess.run(
        [sys.executable, "_driver.py", opponent],
        cwd=root, env=env, capture_output=True, text=True,
    )
    out = "\n".join(l for l in proc.stdout.splitlines()
                    if "open_spiel" not in l and not l.startswith(("2048", "INFO:")))
    print(out.strip())
    if proc.returncode != 0:
        tail = proc.stderr.strip().splitlines()[-12:]
        print("--- stderr ---")
        print("\n".join(tail))
    ok = proc.returncode == 0 and "RESULT: PASS" in proc.stdout
    print("=>", "PASS" if ok else "FAIL")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tarballs", nargs="+")
    ap.add_argument("--opponent", default="self", choices=["self", "random"])
    args = ap.parse_args()
    results = [verify(tb, args.opponent) for tb in args.tarballs]
    print("\nSUMMARY:", "ALL PASS" if all(results) else "SOME FAILED")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
