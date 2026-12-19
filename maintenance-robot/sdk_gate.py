"""Check Runtime 1.4.0 compatibility in every active application manifest."""
from pathlib import Path
from packaging.specifiers import SpecifierSet
from maintain import discover, POLICY
from manifests import pins

# Runtime 1.4.0 wheel metadata: Core >=1.1.2,<2, Work Items >=0.6.1,<0.7, HTTP Helper >=1.0.3,<2.
REQUIRES = {"actions-core": ">=1.1.2,<2", "actions-work-items": ">=0.6.1,<0.7", "actions-http-helper": ">=1.0.3,<2"}


def check(path):
    deps = pins(path.read_text(encoding="utf-8"))
    found = set()
    for pin in deps:
        if pin.package in REQUIRES:
            if (pin.operator not in {"=", "=="} or pin.source != "pypi"
                    or not SpecifierSet(REQUIRES[pin.package]).contains(pin.version)):
                raise ValueError(f"{path}: {pin.package} requires exact compatible pin {REQUIRES[pin.package]}")
            if pin.section != "dev-dependencies":
                found.add(pin.package)
    if "actions-core" not in found or (path.parent.name == "workflow-producer-consumer" and "actions-work-items" not in found):
        raise ValueError(f"{path}: missing runtime SDK declaration")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    files = discover(root)
    if set(files) != set(POLICY["manifests"]):
        raise SystemExit("Active manifest inventory differs from maintenance policy")
    for file in files:
        if file.endswith("package.yaml"):
            check(root / file)
    print(f"Verified {len(files)-1} application manifests")
