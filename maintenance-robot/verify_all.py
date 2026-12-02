"""Run the application's native checks after enforcing the complete catalog inventory."""
import sys
from pathlib import Path

from maintain import discover
from qualify import APPS, main
from sdk_gate import check

root = Path(__file__).resolve().parents[1]
apps = sorted(p for p in discover(root) if p.endswith("/package.yaml"))
if set(apps) != set(APPS):
    raise SystemExit("An active application has no native qualification journey")
args = ["--root", str(root), "--report", sys.argv[1]]
for app in apps:
    check(root / app)
    args.extend(["--manifest", app])
raise SystemExit(main(args))
