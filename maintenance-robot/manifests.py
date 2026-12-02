"""Locate dependency scalar tokens and preserve every byte outside their versions."""
from dataclasses import dataclass
import hashlib
import re

import yaml
from packaging.utils import canonicalize_name
from yaml.nodes import MappingNode, ScalarNode, SequenceNode


@dataclass(frozen=True)
class Pin:
    section: str
    source: str
    package: str
    operator: str
    version: str
    start: int
    end: int


def mapping(node):
    if not isinstance(node, MappingNode):
        raise ValueError("expected a mapping")
    result = {}
    for key, child in node.value:
        if not isinstance(key, ScalarNode) or key.value in result or key.value == "<<":
            raise ValueError("duplicate, merged or complex mapping key")
        result[key.value] = child
    return result


def sequence(node):
    if not isinstance(node, SequenceNode):
        raise ValueError("expected a package list")
    return node.value


def manifest_root(text):
    if len(text) > 262144:
        raise ValueError("manifest exceeds 256 KiB")
    # An anchored scalar can change multiple consumers outside the intended list.
    if any(isinstance(t, (yaml.tokens.AnchorToken, yaml.tokens.AliasToken)) for t in yaml.scan(text)):
        raise ValueError("anchored dependencies require manual review")
    return mapping(yaml.compose(text, Loader=yaml.SafeLoader))


def plan_layers(plan):
    if plan["schema-version"].value != "1":
        raise ValueError("unrecognized RCC plan version")
    if "layers" in plan:
        if set(plan) != {"schema-version", "layers"}:
            raise ValueError("unexpected fields beside provider layers")
        return [mapping(layer) for layer in sequence(plan["layers"])]
    if set(plan) - {"schema-version", "package-managers", "channels", "dependencies", "dev-dependencies"}:
        raise ValueError("unexpected fields in RCC shorthand")
    managers = mapping(plan["package-managers"])
    if "conda" not in managers or managers.keys() - {"conda", "pypi"}:
        raise ValueError("invalid shorthand package managers")
    return [{"provider": managers[key]} for key in ("conda", "pypi") if key in managers]


def shorthand_groups(root, plan, layers):
    owner = layers[0]["provider"].value
    channels = [v.value for v in sequence(plan["channels"])] if "channels" in plan else []
    if channels and (channels != ["conda-forge"] or owner == "uv-runtime"):
        raise ValueError("custom or incompatible shorthand channels")
    source = "uv-runtime" if owner == "uv-runtime" else "conda-forge"
    for section in ("dependencies", "dev-dependencies"):
        if section not in plan:
            continue
        node = plan[section]
        if "spec-version" in root:
            groups = mapping(node)
            if groups.keys() - {"conda-forge", "pypi"}:
                raise ValueError("unsupported shorthand dependency group")
            native = sequence(groups["conda-forge"]) if "conda-forge" in groups else []
            python = sequence(groups["pypi"]) if "pypi" in groups else []
        else:
            if section == "dev-dependencies":
                raise ValueError("robot shorthand has no development dependency group")
            native, python = [], []
            for item in sequence(node):
                if isinstance(item, ScalarNode):
                    native.append(item)
                else:
                    group = mapping(item)
                    if set(group) != {"pip"}:
                        raise ValueError("expected a pip package group in robot shorthand")
                    python.extend(sequence(group["pip"]))
        if python and len(layers) != 2:
            raise ValueError("shorthand PyPI packages require an installer")
        yield section, source, native
        yield section, "pypi", python


def provider_layers(text, root, defaults):
    """Describe declared tool selection without inspecting lock URLs or running installers."""
    guard = root.get("dependencies")
    if not isinstance(guard, ScalarNode) or guard.value != "rcc-provider-plan-v1":
        return []
    plan = mapping(root["rcc"])
    rows = []
    owner_lock = None
    for i, layer in enumerate(plan_layers(plan)):
        provider = layer["provider"].value
        if provider not in defaults or (i == 0) != (provider in {"uv-runtime", "rattler", "micromamba"}):
            raise ValueError("invalid provider or environment ownership order")
        lock = layer.get("tool-lock", layer.get("native-tool-pin"))
        lock_source = None
        if lock is not None:
            lock_source = "declared"
        elif provider == "uv" and owner_lock is not None:
            lock, lock_source = owner_lock, "inherited from uv-runtime"
        if i == 0 and provider == "uv-runtime":
            owner_lock = lock
        version = layer.get("version")
        if lock is not None:
            version = mapping(lock).get("version")
            if version is None:
                raise ValueError("provider lock lacks a version")
        if version is not None and (not isinstance(version, ScalarNode)
                                    or not re.fullmatch(r"[0-9]+(?:\.[0-9]+){2}", version.value)):
            raise ValueError("invalid provider tool version")
        rows.append({"layer": i, "provider": provider, "role": "owner" if i == 0 else "installer",
                     "version": version.value if version is not None else defaults[provider],
                     "selection": lock_source or ("declared version" if "version" in layer else "release default"),
                     "lock_sha256": hashlib.sha256(text[lock.start_mark.index:lock.end_mark.index].encode()).hexdigest()
                     if lock is not None else None})
    return rows


def pins(text, root=None):
    root = manifest_root(text) if root is None else root
    result = []

    seen = set()

    def collect(section, source, scalars):
        for scalar in scalars:
            if not isinstance(scalar, ScalarNode):
                raise ValueError("unsupported dependency entry")
            match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9._-]*)(==|>=|<=|~=|!=|>|<|=)([0-9][A-Za-z0-9.+_-]*)", scalar.value)
            if not match:
                raise ValueError("unsupported dependency expression")
            name, operator, version = match.groups()
            package = canonicalize_name(name)
            if (section, package) in seen:
                raise ValueError("duplicate package in dependency group")
            seen.add((section, package))
            token = text[scalar.start_mark.index:scalar.end_mark.index]
            if scalar.style in ("'", '"'):
                token = token[1:-1]
            if token != scalar.value:
                raise ValueError("escaped or folded dependency requires manual review")
            end = scalar.end_mark.index - int(scalar.style in ("'", '"'))
            result.append(Pin(section, source, package, operator, version, end - len(version), end))

    for section in ("dependencies", "dev-dependencies"):
        node = root.get(section)
        if node is None:
            continue
        if isinstance(node, ScalarNode) and section == "dependencies" and node.value == "rcc-provider-plan-v1":
            plan = mapping(root["rcc"])
            layers = plan_layers(plan)
            if "package-managers" in plan:
                if "dev-dependencies" in root or "dependencies" not in plan:
                    raise ValueError("invalid shorthand dependency envelope")
                for group in shorthand_groups(root, plan, layers):
                    collect(*group)
                continue
            for i, layer in enumerate(layers):
                provider = layer["provider"].value
                if {"tool-lock", "version", "native-tool-pin"} & layer.keys():
                    raise ValueError("custom provider executable requires separate catalog qualification")
                if provider in ("micromamba", "rattler"):
                    if [v.value for v in sequence(layer["channels"])] != ["conda-forge"]:
                        raise ValueError("custom conda channel requires a package policy")
                    source = "conda-forge"
                elif provider in ("uv", "pip"):
                    source = "pypi"
                elif provider == "uv-runtime":
                    source = "uv-runtime"
                else:
                    raise ValueError("unrecognized RCC provider")
                collect(f"rcc.layers[{i}].{provider}", source, sequence(layer["packages"]))
        else:
            for source, packages in mapping(node).items():
                if source not in ("conda-forge", "pypi"):
                    raise ValueError("unrecognized dependency source")
                collect(section, source, sequence(packages))
    if not result:
        raise ValueError("no dependencies recognized")
    return result


def patched(text, replacements):
    desired = {(p.section, p.package): version for p, version in replacements}
    before = pins(text)
    for pin, version in sorted(replacements, key=lambda item: -item[0].start):
        if text[pin.start:pin.end] != pin.version:
            raise ValueError("source no longer matches plan")
        text = text[:pin.start] + version + text[pin.end:]
    expected = [(p.section, p.source, p.package, p.operator, desired.get((p.section, p.package), p.version)) for p in before]
    actual = [(p.section, p.source, p.package, p.operator, p.version) for p in pins(text)]
    if actual != expected:
        raise ValueError("edited manifest does not match the intended dependency changes")
    return text
