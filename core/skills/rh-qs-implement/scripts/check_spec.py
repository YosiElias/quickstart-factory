"""Check the implementation spec's structure and ownership before approval."""

import argparse
from pathlib import Path
import sys

import yaml


class SpecLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(key, deep=deep) for key, _ in node.value]
        if len(keys) != len(set(keys)):
            raise ValueError(f"duplicate YAML key at line {node.start_mark.line + 1}")
        return super().construct_mapping(node, deep=deep)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(record, names, label):
    require(isinstance(record, dict), f"{label}: expected a mapping")
    missing = set(names.split()) - record.keys()
    require(not missing, f"{label}: missing {', '.join(sorted(missing))}")


def unique_ids(records, label):
    require(isinstance(records, list), f"{label}: expected a list")
    ids = set()
    for record in records:
        fields(record, "id", label)
        identifier = record["id"]
        require(isinstance(identifier, str) and identifier.strip(), f"{label}: empty ID")
        require(identifier not in ids, f"{label}: duplicate ID {identifier}")
        ids.add(identifier)
    return ids


def validate_journeys(journeys, criteria):
    require(unique_ids(journeys, "journeys"), "journeys: expected at least one workflow")
    for journey in journeys:
        label = journey["id"]
        fields(journey, "source inputs steps outcome criteria", label)
        for key in ("source", "outcome"):
            value = journey[key]
            require(isinstance(value, str) and value.strip(), f"{label}: missing {key}")
        for key in ("inputs", "steps", "criteria"):
            values = journey[key]
            require(isinstance(values, list) and all(isinstance(v, str) and v.strip() for v in values),
                    f"{label}: {key} must be a list of nonempty strings")
            require(values or key == "inputs", f"{label}: missing {key}")
        unknown = set(journey["criteria"]) - criteria
        require(not unknown, f"{label}: unknown criteria {', '.join(sorted(unknown))}")


def validate(spec, *, existing_approval=False):
    fields(
        spec, "spec_version quickstart_name slug skill created_at inputs scope conventions contracts "
        "build_order components acceptance_criteria human_review deviations dependencies validation_rules",
        "spec",
    )
    require(spec["spec_version"] == 1 and spec["skill"] == "rh-qs-implement", "invalid spec header")
    require(isinstance(spec["components"], dict) and spec["components"], "expected component work units")
    fields(spec["scope"], "in_scope out_of_scope open_questions", "scope")
    fields(spec["human_review"], "summary decisions_requiring_approval deferred", "human_review")
    fields(spec["build_order"], "units cycle_breaks", "build_order")
    unique_ids(spec["scope"]["open_questions"], "open questions")
    components = spec["components"]
    contract_ids = unique_ids(spec["contracts"], "contracts")
    groups = [spec["acceptance_criteria"]]
    application_ids = set()
    file_owners = {}
    for name, unit in components.items():
        fields(unit, "work_unit_id delivery type package_path role depends_on owns_contracts "
               "consumes_contracts files_to_create files_to_modify env_vars references "
               "implementation_freedom constraints acceptance_criteria", name)
        require(unit["work_unit_id"] == name, f"{name}: work_unit_id must match component ID")
        require(unit["delivery"] in {"application", "chart", "rhoai"}, f"{name}: invalid delivery")
        if unit["delivery"] == "application":
            application_ids.add(name)
        require(set(unit["depends_on"]) <= components.keys() - {name}, f"{name}: invalid dependencies")
        owner = name if unit["delivery"] == "application" else "helm-integrator"
        for entry in unit["files_to_create"] + unit["files_to_modify"]:
            fields(entry, "path", name)
            path = entry["path"]
            require(file_owners.setdefault(path, owner) == owner, f"{path}: multiple writers")
        for key in ("owns_contracts", "consumes_contracts"):
            require(set(unit[key]) <= contract_ids, f"{name}: unknown contract in {key}")
        groups.append(unit["acceptance_criteria"])

    order = spec["build_order"]["units"]
    require(isinstance(order, list) and len(order) == len(application_ids) and set(order) == application_ids,
            "build_order must contain each application work unit exactly once")
    for index, name in enumerate(order):
        dependencies = set(components[name]["depends_on"]) & application_ids
        require(dependencies <= set(order[:index]), f"{name}: dependency follows its consumer")

    paths = set()
    for contract in spec["contracts"]:
        identifier = contract["id"]
        fields(contract, "kind path owner consumers guarantees verification change_policy", identifier)
        path = contract["path"]
        require(path.startswith("contracts/") and ".." not in Path(path).parts, f"{identifier}: invalid path")
        require(path not in paths and path not in file_owners, f"{path}: multiple writers")
        paths.add(path)
        owners = {name for name, unit in components.items() if identifier in unit["owns_contracts"]}
        consumers = {name for name, unit in components.items() if identifier in unit["consumes_contracts"]}
        require(owners == {contract["owner"]}, f"{identifier}: inconsistent owner")
        require(consumers == set(contract["consumers"]), f"{identifier}: inconsistent consumers")

    criteria = set()
    for group in groups:
        ids = unique_ids(group, "criteria")
        require(not criteria & ids, "criterion IDs must be unique across work units and global checks")
        criteria.update(ids)
        for criterion in group:
            fields(criterion, "id statement verify evidence_required status", "criterion")
            fields(criterion["verify"], "approach expect", criterion["id"])
            for value in (criterion["statement"], criterion["evidence_required"],
                          criterion["verify"]["approach"], criterion["verify"]["expect"]):
                require(isinstance(value, str) and value.strip(), f"{criterion['id']}: missing behavior or check")

    # Older approved runs must remain readable. New approvals always require journeys.
    if not existing_approval or "journeys" in spec:
        fields(spec, "journeys", "spec")
        validate_journeys(spec["journeys"], criteria)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    args = parser.parse_args()
    try:
        validate(yaml.load(args.spec.read_text(), Loader=SpecLoader))
    except (OSError, KeyError, TypeError, AttributeError, ValueError, yaml.YAMLError) as error:
        sys.exit(f"Invalid implementation spec: {error}")
    print("Implementation spec structure and ownership passed")


if __name__ == "__main__":
    main()
