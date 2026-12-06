"""Require verified runtime inputs for the selected deployment option."""

import argparse
import hashlib
import json
from pathlib import Path

import yaml


MANIFEST = ".qs-factory/pipeline/implementation-manifest.yaml"


def read_mapping(path):
    data = yaml.safe_load(path.read_text())
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a mapping")
    return data


def text(value):
    return isinstance(value, str) and bool(value.strip())


def plan(project, analysis):
    options = analysis.get("deployment_options") or []
    selected = analysis.get("selected_option_id")
    option_ids = {option["id"] for option in options}
    if len(option_ids) != len(options):
        raise ValueError("duplicate deployment option")
    if options:
        if selected not in option_ids:
            raise ValueError("select a deployment option first")
        commands = next(option["deploy_commands"] for option in options if option["id"] == selected)
        if commands != analysis.get("deploy_commands"):
            raise ValueError("deploy commands do not match the selected option")
    elif selected is not None:
        raise ValueError("selected_option_id must be empty for a single deployment path")
    namespace = analysis.get("namespace")
    if not text(namespace) or not analysis.get("deploy_commands"):
        raise ValueError("deployment analysis must include the namespace and deploy commands")

    manifest = project / MANIFEST
    helm = (read_mapping(manifest).get("helm") or {}) if manifest.exists() else {}
    inventory = helm.get("runtime_inputs", analysis.get("runtime_inputs"))
    if not isinstance(inventory, list):
        raise ValueError("expected runtime_inputs from the manifest or the project analyzer")
    required = []
    seen = set()
    for item in inventory:
        if not isinstance(item, dict) or set(item) - {
            "id", "required", "action", "applies_to", "value_path", "resource_ref"
        }:
            raise ValueError("runtime inputs must use the documented reference fields")
        identifier = item.get("id")
        if not text(identifier) or identifier in seen:
            raise ValueError("runtime inputs require unique nonempty IDs")
        seen.add(identifier)
        applies = item.get("applies_to", [])
        if not isinstance(applies, list) or not set(applies) <= option_ids:
            raise ValueError(f"{identifier}: applies_to must list known deployment option IDs")
        if not isinstance(item.get("required"), bool) or not text(item.get("action")):
            raise ValueError(f"{identifier}: provide required and an operator action")
        value_path = item.get("value_path")
        ref = item.get("resource_ref")
        if (value_path is not None and not text(value_path)) or (value_path is None and ref is None):
            raise ValueError(f"{identifier}: provide a chart value path or resource reference")
        if ref is not None and (
            not isinstance(ref, dict)
            or set(ref) - {"kind", "name", "key"}
            or not all(text(ref.get(field)) for field in ("kind", "name"))
            or ("key" in ref and not text(ref["key"]))
            or (ref["kind"].lower() == "secret" and not text(ref.get("key")))
        ):
            raise ValueError(f"{identifier}: provide resource kind and name, plus a key for a Secret")
        if item["required"] and (not applies or selected in applies):
            required.append(item)
    binding = {"selected_option_id": selected, "namespace": namespace, "required_inputs": required}
    fingerprint = {**binding, "project": str(project.resolve()), "deploy_commands": analysis["deploy_commands"]}
    binding["plan_hash"] = "sha256:" + hashlib.sha256(json.dumps(fingerprint, sort_keys=True).encode()).hexdigest()
    return binding


def preflight(binding, evidence):
    if evidence.get("plan_hash") != binding["plan_hash"]:
        evidence = {}
    resolved = evidence.get("resolved", {})
    if not isinstance(resolved, dict):
        raise ValueError("resolved must map input IDs to evidence references")
    return [item for item in binding["required_inputs"] if not text(resolved.get(item["id"]))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("--describe", action="store_true")
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    try:
        binding = plan(args.project, read_mapping(args.analysis))
        if args.describe:
            print(yaml.safe_dump(binding, sort_keys=False), end="")
            return 0
        evidence = read_mapping(args.evidence) if args.evidence and args.evidence.is_file() else {}
        unresolved = preflight(binding, evidence)
        for item in unresolved:
            refs = [item["value_path"]] if item.get("value_path") else []
            if item.get("resource_ref"):
                ref = item["resource_ref"]
                refs.append(f"{ref['kind']}/{ref['name']}" + (f" key {ref['key']}" if "key" in ref else ""))
            print(f"[blocked] {item['id']} ({', '.join(refs)}) — {item['action']}")
        if unresolved:
            return 2
        print("[passed] runtime prerequisites")
        return 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError, yaml.YAMLError) as error:
        parser.exit(2, f"[blocked] runtime prerequisites: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
