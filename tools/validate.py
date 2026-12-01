#!/usr/bin/env python3
"""Validate record conformance and provenance declarations, never physical truth.

All JSON Schemas are resolved from this checkout. Validation performs no network
requests, executes no contributed files, and does not certify an experiment.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
from itertools import chain
import json
import math
from pathlib import Path, PurePosixPath
import re
import sys
from typing import Any
from urllib.parse import unquote, urlsplit

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from knowledge import Article, parse_article, parse_sources

SCHEMA_NAMES = ("common", "sources", "problem", "protocol", "experiment")
SCHEMA_NAMESPACE = "urn:open-printlab:schema:"
RAW_EVIDENCE_KINDS = {"photo", "measurement", "log"}
UNKNOWN_WORDS = {"unknown", "n/a", "na", "none", "null", "tbd", "todo", "未知", "未提供", "待填写", "不详"}
SETTING_UNITS = {
    "nozzle_temperature": "°C",
    "bed_temperature": "°C",
    "chamber_temperature": "°C",
    "fan_speed": "%",
    "layer_height": "mm",
    "line_width": "mm",
    "flow_ratio": "ratio",
    "pressure_advance": "s",
    "retraction_length": "mm",
    "retraction_speed": "mm/s",
    "outer_wall_speed": "mm/s",
    "support_top_z_gap": "mm",
    "support_interface_layers": "count",
    "fit_clearance": "mm",
    "infill_density": "%",
    "wall_loops": "count",
}
# Version 1 only supports explicit, slicer-verifiable object overrides. Shared
# machine/filament state needs a separately designed protocol, not a silent
# per-object override. This is intentionally not a general G-code interpreter.
SHARED_ONLY_SETTINGS = {
    "nozzle_temperature", "bed_temperature", "chamber_temperature",
    "fan_speed", "pressure_advance", "retraction_length", "retraction_speed",
}
CORE_SHARED_SETTINGS = {"nozzle_temperature", "bed_temperature", "layer_height"}


def _finding(code: str, path: str, message: str) -> dict[str, str]:
    return {"code": code, "path": path, "message": message}


def _pointer(parts: Any) -> str:
    return "".join("/" + str(part).replace("~", "~0").replace("/", "~1") for part in parts)


def _display_path(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _within(root: Path, path: Path) -> bool:
    return path.resolve().is_relative_to(root.resolve())


def _has_symlink_component(root: Path, path: Path) -> bool:
    """Check before resolution so in-repository aliases cannot hide a change."""
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        return True
    current = root
    for part in parts:
        current = current / part
        if current.is_symlink():
            return True
    return False


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON object key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"Non-finite number is not valid JSON: {value}")


def _finite_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"Number is outside the supported finite range: {value}")
    return parsed


def _timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00").replace("z", "+00:00"))


def _read_data(root, path, findings, decode, error_code, revisions=None):
    location = _display_path(root, path)
    if _has_symlink_component(root, path) or not _within(root, path):
        findings.append(_finding("unsafe_record_path", location, "Canonical files must be regular paths without symlink components or repository escapes."))
        return None
    if not path.is_file():
        findings.append(_finding("missing_file", location, "Required file is missing."))
        return None
    try:
        raw = path.read_bytes()
        value = decode(raw.decode("utf-8"))
        if revisions is not None:
            revisions[location] = "sha256:" + hashlib.sha256(raw).hexdigest()
        return value
    except (OSError, UnicodeError, ValueError) as exc:
        findings.append(_finding(error_code, location, str(exc)))
        return None


def _read_json(root: Path, path: Path, findings: list[dict[str, str]], *, revisions=None) -> Any:
    def decode(text):
        return json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_constant, parse_float=_finite_float)
    return _read_data(root, path, findings, decode, "invalid_json", revisions)


def _load_validators(root: Path, findings: list[dict[str, str]]) -> dict[str, Draft202012Validator]:
    schemas: dict[str, Any] = {}
    registry = Registry()
    # Accept a repository root or its schemas directory. Using an explicit
    # directory is useful in trusted-base CI and must not fall back to PR data.
    schema_directory = root if root.name == "schemas" or (root / "common.schema.json").is_file() else root / "schemas"
    for name in SCHEMA_NAMES:
        path = schema_directory / f"{name}.schema.json"
        schema = _read_json(root, path, findings)
        if schema is None:
            continue
        try:
            Draft202012Validator.check_schema(schema)
            expected_id = f"{SCHEMA_NAMESPACE}{name}:1.0.0"
            if schema.get("$id") != expected_id:
                raise ValueError(f"Expected schema $id {expected_id}")
            resource = Resource.from_contents(schema)
            registry = registry.with_resource(expected_id, resource)
            schemas[name] = schema
        except Exception as exc:
            findings.append(_finding("invalid_schema", _display_path(root, path), str(exc)))
    if len(schemas) != len(SCHEMA_NAMES):
        return {}
    return {name: Draft202012Validator(schema, registry=registry, format_checker=FormatChecker()) for name, schema in schemas.items()}


def _schema_findings(validator: Draft202012Validator, record: Any, path: str) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    try:
        for error in sorted(validator.iter_errors(record), key=lambda item: (str(list(item.absolute_path)), item.message)):
            findings.append(_finding("schema", path + "#" + _pointer(error.absolute_path), error.message))
    except Exception as exc:
        # Broken/unresolvable schema references must fail closed; the validator
        # is never allowed to retrieve a replacement schema from the network.
        findings.append(_finding("schema_resolution", path, str(exc)))
    return findings


def _unknown_findings(value: Any, path: str) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    if isinstance(value, dict):
        if "value" in value and "unknown_reason" in value:
            actual, reason = value["value"], value["unknown_reason"]
            if actual is None and (not isinstance(reason, str) or not reason.strip()):
                findings.append(_finding("unknown_without_reason", path, "An unknown value requires a nonempty unknown_reason."))
            if actual is not None and reason is not None:
                findings.append(_finding("known_with_unknown_reason", path, "A known value must have unknown_reason: null."))
            if isinstance(actual, str) and actual.strip().casefold() in UNKNOWN_WORDS:
                findings.append(_finding("placeholder_as_fact", path, "Use value: null and an unknown_reason instead of a placeholder fact."))
        for key, child in value.items():
            findings.extend(_unknown_findings(child, path + "/" + str(key)))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            findings.extend(_unknown_findings(child, path + "/" + str(index)))
    return findings


def _safe_http_url(value: str) -> bool:
    if any(ord(char) < 33 for char in value) or "\\" in value:
        return False
    try:
        parsed = urlsplit(value)
        parsed.port
        return parsed.scheme in {"http", "https"} and bool(parsed.hostname) and parsed.username is None and parsed.password is None
    except ValueError:
        return False


def _attachment_findings(root: Path, attachment: dict[str, Any], path: str) -> list[dict[str, str]]:
    value = attachment["path"]
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", value):
        if not _safe_http_url(value):
            return [_finding("unsafe_attachment_path", path, "Evidence URL must use http(s), include a host, and contain no credentials or controls.")]
        # A remote content hash is a contributor declaration. No network request
        # or claim of remote file verification is made here.
        return []
    decoded = value
    for _ in range(4):
        decoded_next = unquote(decoded)
        if decoded_next == decoded:
            break
        decoded = decoded_next
    pieces = decoded.split("/")
    if (
        not value or decoded.startswith("/") or "\\" in decoded
        or "?" in decoded or "#" in decoded or ":" in decoded
        or any(ord(char) < 32 for char in decoded)
        or any(piece in {"", ".", ".."} or piece.startswith(".") for piece in pieces)
        or PurePosixPath(decoded).is_absolute()
    ):
        return [_finding("unsafe_attachment_path", path, "Attachment must be a public relative path without traversal, hidden components, or a safe http(s) URL.")]
    # Encoded filenames are not decoded for file access. Decode above only to
    # reject disguises of unsafe paths; local paths refer to literal filenames.
    target = root / value
    if _has_symlink_component(root, target) or not _within(root, target):
        return [_finding("unsafe_attachment_path", path, "Attachments must not use symlinks or resolve outside the repository.")]
    if not target.is_file():
        return [_finding("missing_attachment", path, "Local evidence attachment does not exist.")]
    try:
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
    except OSError as exc:
        return [_finding("unreadable_attachment", path, str(exc))]
    if actual != attachment["sha256"]:
        return [_finding("attachment_hash_mismatch", path, "Local attachment bytes do not match the recorded SHA-256.")]
    return []


def _duplicate_keys(items: list[dict[str, Any]], key: str, path: str, code: str) -> list[dict[str, str]]:
    seen: set[Any] = set()
    findings: list[dict[str, str]] = []
    for index, item in enumerate(items):
        actual = item[key]
        if actual in seen:
            findings.append(_finding(code, f"{path}/{index}/{key}", f"Duplicate {key}: {actual}"))
        seen.add(actual)
    return findings


def _settings_findings(settings: list[dict[str, Any]], path: str, *, specimen: bool = False) -> list[dict[str, str]]:
    findings = _duplicate_keys(settings, "key", path, "duplicate_setting")
    for index, setting in enumerate(settings):
        location = f"{path}/{index}"
        key, value = setting["key"], setting["value"]
        if setting["unit"] != SETTING_UNITS[key]:
            findings.append(_finding("setting_unit", location, f"{key} requires unit {SETTING_UNITS[key]}."))
        if specimen and key in SHARED_ONLY_SETTINGS:
            findings.append(_finding("shared_setting_override", location, f"{key} is shared state in protocol version 1 and cannot be a specimen override."))
        if value is None:
            continue
        if key in {"fan_speed", "infill_density"} and not 0 <= value <= 100:
            findings.append(_finding("setting_range", location, "A percentage setting must be between 0 and 100."))
        if key in {"support_interface_layers", "wall_loops"} and (value < 0 or int(value) != value):
            findings.append(_finding("setting_range", location, "A count setting must be a nonnegative integer."))
        if key in {"layer_height", "line_width", "flow_ratio", "outer_wall_speed"} and value <= 0:
            findings.append(_finding("setting_range", location, "This setting must be greater than zero."))
        if key in {"nozzle_temperature", "bed_temperature", "chamber_temperature", "pressure_advance", "retraction_length", "retraction_speed", "support_top_z_gap"} and value < 0:
            findings.append(_finding("setting_range", location, "This setting cannot be negative."))
    return findings


def _measurement_findings(measurement: dict[str, Any], path: str) -> list[dict[str, str]]:
    value, unit = measurement["value"], measurement["unit"]
    if value is None:
        return []
    if unit == "boolean":
        valid = isinstance(value, bool)
    elif unit == "category":
        valid = isinstance(value, str) and bool(value.strip())
    else:
        valid = isinstance(value, (int, float)) and not isinstance(value, bool)
        if valid and unit == "count":
            valid = value >= 0 and int(value) == value
    return [] if valid else [_finding("measurement_type", path, f"Measurement value is not valid for unit {unit}.")]


def _experiment_findings(record: dict[str, Any], root: Path, path: str, protocol: dict[str, Any] | None) -> list[dict[str, str]]:
    findings = _unknown_findings(record, path + "#")
    run = record["run"]
    status = record["status"]
    base = path + "#"
    findings.extend(_duplicate_keys(run["specimens"], "id", base + "/run/specimens", "duplicate_specimen"))
    findings.extend(_duplicate_keys(record["attachments"], "id", base + "/attachments", "duplicate_attachment"))
    findings.extend(_duplicate_keys(record["observations"], "specimen_id", base + "/observations", "duplicate_observation"))
    findings.extend(_settings_findings(run["shared_settings"], base + "/run/shared_settings"))
    shared_keys = {setting["key"] for setting in run["shared_settings"]}
    for key in sorted(CORE_SHARED_SETTINGS - shared_keys):
        findings.append(_finding("missing_shared_setting", base + "/run/shared_settings", f"Record {key}, using an explicit unknown with reason if necessary."))
    specimens = {item["id"]: item for item in run["specimens"]}
    for index, specimen in enumerate(run["specimens"]):
        findings.extend(_settings_findings(specimen["overrides"], f"{base}/run/specimens/{index}/overrides", specimen=True))
    attachments = {item["id"]: item for item in record["attachments"]}
    for index, attachment in enumerate(record["attachments"]):
        findings.extend(_attachment_findings(root, attachment, f"{base}/attachments/{index}/path"))
    measurements = {item["key"]: item for item in protocol["measurements"]} if protocol else None
    for index, observation in enumerate(record["observations"]):
        location = f"{base}/observations/{index}"
        if observation["specimen_id"] not in specimens:
            findings.append(_finding("dangling_specimen", location + "/specimen_id", "Observation refers to a specimen not present in this run."))
        findings.extend(_duplicate_keys(observation["measurements"], "key", location + "/measurements", "duplicate_measurement"))
        observed_keys = {item["key"] for item in observation["measurements"]}
        if measurements is not None and observed_keys != set(measurements):
            findings.append(_finding("measurement_set", location + "/measurements", "Record every protocol measurement exactly once; use null with a reason for unmeasured items."))
        for measure_index, measurement in enumerate(observation["measurements"]):
            mpath = f"{location}/measurements/{measure_index}"
            findings.extend(_measurement_findings(measurement, mpath))
            if measurements and measurement["key"] in measurements and measurement["unit"] != measurements[measurement["key"]]["unit"]:
                findings.append(_finding("measurement_unit", mpath + "/unit", "Measurement unit differs from the referenced protocol."))
        for evidence_id in observation["evidence_ids"]:
            attachment = attachments.get(evidence_id)
            if attachment is None:
                findings.append(_finding("dangling_evidence", location + "/evidence_ids", f"Missing attachment ID: {evidence_id}"))
            elif attachment["kind"] not in RAW_EVIDENCE_KINDS:
                findings.append(_finding("non_observational_evidence", location + "/evidence_ids", "A print project or G-code describes instructions, not an observed print result."))
    if status == "completed":
        observed_specimens = {item["specimen_id"] for item in record["observations"]}
        for specimen_id in sorted(set(specimens) - observed_specimens):
            findings.append(_finding("unreported_specimen", base + "/observations", f"Completed run has no result for specimen {specimen_id}; report failures or unmeasured outcomes too."))
        for key, cell in record["versions"].items():
            if cell["value"] is None:
                findings.append(_finding("missing_version_snapshot", base + "/versions/" + key, "Completed experiments require the actual source/tool/protocol revision snapshot."))
        for key in ("submitted_by", "physical_operator_id"):
            if record["provenance"][key].startswith("replace-"):
                findings.append(_finding("placeholder_provenance", base + "/provenance/" + key, "Replace template provenance before recording a completed print."))
    provenance = record["provenance"]
    if provenance["execution"] == "not_executed":
        if record["observations"] or record["attachments"] or provenance["physical_operator_id"] is not None or provenance["printed_at"] is not None:
            findings.append(_finding("unexecuted_results", base + "/provenance", "An unexecuted record cannot include physical results or execution provenance."))
    else:
        if provenance["physical_operator_id"] is None or provenance["printed_at"] is None:
            findings.append(_finding("missing_physical_provenance", base + "/provenance", "A physical print requires an operator declaration and printed_at timestamp."))
        elif _timestamp(provenance["printed_at"]) > _timestamp(provenance["recorded_at"]):
            findings.append(_finding("timestamp_order", base + "/provenance", "printed_at must not be after recorded_at."))
        if status == "aborted" and (not record["observations"] or not record["attachments"]):
            findings.append(_finding("missing_aborted_evidence", base, "An aborted physical print must report what happened and include evidence."))
    replication = record["replication"]
    if replication["of_experiment_id"] is None and replication["independence"] != "not_applicable":
        findings.append(_finding("replication_declaration", base + "/replication", "Without a replication target, independence must be not_applicable."))
    if replication["of_experiment_id"] is not None:
        if replication["independence"] == "not_applicable":
            findings.append(_finding("replication_declaration", base + "/replication", "A replication target requires an explicit independence assessment."))
        if status == "planned" and replication["independence"] != "not_assessed":
            findings.append(_finding("premature_independence", base + "/replication", "A planned print cannot claim physical replication independence."))
    return findings


def validate_experiment(record: dict[str, Any], root: Path, *, path: str = "<experiment>", protocol: dict[str, Any] | None = None, schema_root: Path | None = None) -> list[dict[str, str]]:
    """Validate one in-memory experiment; repository checks resolve its links.

    This helper is suitable for drafts. Pass a protocol to check measurement
    completeness. Use validate_repository for global references and duplicate
    runs/evidence. An empty result means conformance, not verified print truth.
    """
    root = Path(root).resolve()
    findings: list[dict[str, str]] = []
    try:
        json.dumps(record, allow_nan=False)
    except (ValueError, TypeError) as exc:
        return [_finding("invalid_json", path, str(exc))]
    validators = _load_validators(Path(schema_root).resolve() if schema_root is not None else root, findings)
    if not validators:
        return findings
    findings.extend(_schema_findings(validators["experiment"], record, path))
    if not findings:
        findings.extend(_experiment_findings(record, root, path, protocol))
    return findings


RecordMap = dict[str, tuple[dict[str, Any], str]]


@dataclass
class PublicLibrary:
    sources: list = field(default_factory=list)
    records: dict[str, RecordMap] = field(default_factory=dict)
    articles: dict[str, Article] = field(default_factory=dict)


def _load_records(root: Path, directory: Path, kind: str, validator: Draft202012Validator,
                  findings: list[dict[str, str]], *, private: bool = False, articles=None,
                  file_pattern: str = "*", revisions=None) -> RecordMap:
    records: RecordMap = {}
    location = _display_path(root, directory)
    if _has_symlink_component(root, directory) or not _within(root, directory):
        findings.append(_finding("unsafe_record_path", location, "Record directories must not use symlinks or escape the repository."))
        return records
    if private and not directory.exists() and (not directory.parent.exists() or directory.parent.is_dir()):
        return records
    if not directory.is_dir():
        findings.append(_finding("missing_directory", location, "Record directory is missing or is not a directory."))
        return records
    for file_path in sorted(directory.rglob(file_pattern)):
        path = _display_path(root, file_path)
        if file_path.is_symlink():
            findings.append(_finding("unsafe_record_path", path, "Record paths cannot be symlinks."))
            continue
        if ".local" in file_path.relative_to(directory).parts:
            if not private:
                findings.append(_finding("unexpected_data_file", path, "Private files belong in the repository's .local directory."))
            continue
        is_article = kind in ("problem", "protocol") and file_path.suffix == ".md"
        if file_path.suffix != ".json" and not is_article:
            if not private and file_path.is_file() and file_path.name != ".gitkeep":
                findings.append(_finding("unexpected_data_file", path, f"Unsupported {kind} record format."))
            continue
        previous = len(findings)
        if is_article:
            article = _read_data(root, file_path, findings, lambda text: parse_article(text, kind, file_path.stem), "invalid_markdown", revisions)
            if article is None:
                continue
            record = article.record
            if articles is not None:
                articles[path] = article
        else:
            record = _read_json(root, file_path, findings, revisions=revisions)
        if len(findings) != previous:
            continue
        errors = _schema_findings(validator, record, path)
        findings.extend(errors)
        if errors:
            continue
        record_id = record["id"]
        if file_path.stem != record_id:
            findings.append(_finding("filename_id_mismatch", path, "Record filename must match its stable id."))
        if record_id in records:
            findings.append(_finding("duplicate_id", path, f"Duplicate {kind} ID: {record_id}"))
            continue
        records[record_id] = (record, path)
    return records


def read_protocol_for_draft(root: Path, protocol_id: str) -> tuple[dict, str]:
    """A private plan only needs the chosen protocol, even during other edits."""
    if not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", protocol_id):
        raise ValueError("Invalid protocol ID")
    findings = []
    validators = _load_validators(root, findings)
    revisions = {}
    records: RecordMap = {}
    if validators:
        records = _load_records(root, root / "data/protocols", "protocol", validators["protocol"], findings,
                                file_pattern=protocol_id + ".*", revisions=revisions)
    if findings:
        raise ValueError(json.dumps(findings, ensure_ascii=False))
    if protocol_id not in records:
        raise ValueError(f"Unknown protocol ID: {protocol_id}")
    protocol, path = records[protocol_id]
    return protocol, revisions[path]


def _check_refs(findings: list[dict[str, str]], ids: list[str], available: Any, path: str, name: str) -> None:
    for ref_id in ids:
        if ref_id not in available:
            findings.append(_finding("dangling_reference", path, f"Unknown {name} ID: {ref_id}"))


def _check_experiments(root: Path, experiments: RecordMap, problems: RecordMap, protocols: RecordMap,
                       findings: list[dict[str, str]], *, public: RecordMap | None = None) -> None:
    """Check one collection, optionally resolving private links against checked public records."""
    if public is None:
        public = {}
    available = public | experiments
    run_owners: dict[str, str] = {}
    evidence_owners: dict[tuple[str, str], str] = {}
    links: dict[str, list[str]] = defaultdict(list)

    def correction_origin(record_id: str, collection: RecordMap) -> str:
        visited: set[str] = set()
        while record_id not in visited and record_id in collection:
            visited.add(record_id)
            target_id = collection[record_id][0]["correction_of"]
            if target_id is None or target_id not in collection:
                return record_id
            record_id = target_id
        return record_id  # Cycles are separately rejected below.

    # A retained private copy and a published copy may have different attachments.
    # Keep both sets of evidence linked to their original run.
    public_references = ((False, item) for item in public.values())
    current_records = ((True, item) for item in experiments.values())
    for in_scope, (record, path) in chain(public_references, current_records):
        record_id = record["id"]
        if in_scope:
            _check_refs(findings, record["problem_ids"], problems, path + "#/problem_ids", "problem")
            _check_refs(findings, [record["protocol_id"]], protocols, path + "#/protocol_id", "protocol")
            protocol_entry = protocols.get(record["protocol_id"])
            protocol = protocol_entry[0] if protocol_entry else None
            if protocol and not set(record["problem_ids"]).issubset(protocol["applicable_problem_ids"]):
                findings.append(_finding("protocol_scope", path + "#/problem_ids", "Experiment problems are outside this protocol's declared applicability."))
            findings.extend(_experiment_findings(record, root, path, protocol))
        run_id = record["run"]["id"]
        correction_id = record["correction_of"]
        origin_id = correction_origin(record_id, available if in_scope else public)
        if run_id in run_owners and origin_id != run_owners[run_id]:
            findings.append(_finding("duplicate_run", path + "#/run/id", f"Run already appears in {run_owners[run_id]}; several specimens on one plate are one run."))
        else:
            run_owners.setdefault(run_id, origin_id)
        if record["provenance"]["execution"] == "physical_print":
            for attachment in record["attachments"]:
                if attachment["kind"] not in RAW_EVIDENCE_KINDS:
                    continue
                # Relative files in the public and private stores have distinct roots.
                path_key = "path"
                if not in_scope and not _safe_http_url(attachment["path"]):
                    path_key = "public_path"
                for evidence_key in (("sha256", attachment["sha256"]), (path_key, attachment["path"])):
                    owner = evidence_owners.get(evidence_key)
                    if owner and owner != origin_id:
                        findings.append(_finding("reused_physical_evidence", path + "#/attachments", f"Evidence is already associated with {owner}; it cannot substantiate a new physical run."))
                    else:
                        evidence_owners.setdefault(evidence_key, origin_id)
        for relation, target_id in (("replication", record["replication"]["of_experiment_id"]), ("correction", correction_id)):
            if target_id is None:
                continue
            if in_scope or record_id not in experiments:
                links[record_id].append(target_id)
            if not in_scope:
                continue  # This public record was validated in its own collection.
            target_entry = available.get(target_id)
            if target_entry is None:
                findings.append(_finding("dangling_reference", path + "#/" + relation, f"Unknown experiment ID: {target_id}"))
                continue
            target = target_entry[0]
            if target_id == record_id:
                findings.append(_finding("self_reference", path + "#/" + relation, "An experiment cannot replicate or correct itself."))
            if relation == "correction":
                if target["run"]["id"] != run_id:
                    findings.append(_finding("correction_run_mismatch", path + "#/correction_of", "A correction must retain the original physical run ID."))
                if record["replication"]["of_experiment_id"] is not None:
                    findings.append(_finding("correction_is_replication", path + "#/replication", "A correction is not a new replication."))
                original_evidence = {(item["id"], item["kind"], item["path"], item["sha256"]) for item in target["attachments"]}
                retained_evidence = {(item["id"], item["kind"], item["path"], item["sha256"]) for item in record["attachments"]}
                if not original_evidence.issubset(retained_evidence):
                    findings.append(_finding("correction_drops_evidence", path + "#/attachments", "An appended correction must retain original raw evidence references; add evidence without rewriting the original."))
                if not record["notes"]:
                    findings.append(_finding("correction_without_explanation", path + "#/notes", "An appended correction requires an explanation."))
                if _timestamp(record["provenance"]["recorded_at"]) < _timestamp(target["provenance"]["recorded_at"]):
                    findings.append(_finding("correction_timestamp", path + "#/provenance/recorded_at", "A correction cannot predate the record it corrects."))
                continue
            if target["status"] != "completed":
                findings.append(_finding("replication_target_status", path + "#/replication", "Replication targets must be completed experiments."))
            if run_id == target["run"]["id"]:
                findings.append(_finding("replication_same_run", path + "#/replication", "Specimens or corrections from one run are not independent replications."))
            if target["protocol_id"] != record["protocol_id"]:
                findings.append(_finding("replication_protocol", path + "#/protocol_id", "A replication must use the referenced experiment's protocol; otherwise record a new experiment."))
            if record["replication"]["independence"] == "different_operator_declared" and record["provenance"]["physical_operator_id"] == target["provenance"]["physical_operator_id"]:
                findings.append(_finding("replication_same_operator", path + "#/replication/independence", "The same declared operator cannot be labelled a different-operator replication."))

    # Check graph cycles without treating multiple AI reviews as observations.
    active: set[str] = set()
    finished: set[str] = set()

    def visit(record_id: str) -> None:
        if record_id in active:
            findings.append(_finding("reference_cycle", available[record_id][1], "Correction/replication references contain a cycle."))
            return
        if record_id in finished:
            return
        active.add(record_id)
        for target_id in links.get(record_id, []):
            if target_id in available:
                visit(target_id)
        active.remove(record_id)
        finished.add(record_id)

    for record_id in available:
        visit(record_id)


def validate_repository(root: Path, *, schema_root: Path | None = None) -> list[dict[str, str]]:
    """Return deterministic {code,path,message} findings for canonical data.

    Trusted CI must pass its base checkout or base schemas directory as
    schema_root when root points at an untrusted contribution checkout. It
    must also import this module from the trusted checkout rather than execute
    a contributor's validator.
    """
    _, _, findings = _inspect_repository(root, schema_root=schema_root)
    return findings


def read_local_history(root: Path, *, workspace_root: Path | None = None) -> tuple[RecordMap, list[dict[str, str]]]:
    """Validate against the installed library and return paths relative to the printing project."""
    _, records, findings = _inspect_repository(root, workspace_root=workspace_root or root)
    return records, findings


def read_public_library(root: Path) -> PublicLibrary:
    library, _, findings = _inspect_repository(root)
    if findings:
        raise ValueError(json.dumps(findings, ensure_ascii=False))
    return library


def _inspect_repository(root: Path, *, schema_root: Path | None = None, workspace_root: Path | None = None):
    root = Path(root).resolve()
    findings: list[dict[str, str]] = []
    validators = _load_validators(Path(schema_root).resolve() if schema_root is not None else root, findings)
    library = PublicLibrary()
    if not validators:
        return library, {}, findings
    markdown_path = root / "data/sources.md"
    json_path = root / "data/sources.json"
    if markdown_path.exists() or markdown_path.is_symlink():
        sources_path = markdown_path
        if json_path.exists() or json_path.is_symlink():
            findings.append(_finding("duplicate_source_registry", "data/sources.md", "Only one source registry is allowed."))
        sources = _read_data(root, sources_path, findings, parse_sources, "invalid_markdown")
    else:
        sources_path = json_path
        sources = _read_json(root, sources_path, findings)
    source_location = _display_path(root, sources_path)
    source_ids: set[str] = set()
    if sources is not None:
        errors = _schema_findings(validators["sources"], sources, source_location)
        findings.extend(errors)
        if not errors:
            library.sources = sources
            findings.extend(_duplicate_keys(sources, "id", source_location + "#", "duplicate_source"))
            source_ids = {source["id"] for source in sources}
            for index, source in enumerate(sources):
                if not _safe_http_url(source["url"]):
                    findings.append(_finding("unsafe_source_url", f"{source_location}#/{index}/url", "Source URL must be a safe http(s) URL."))
    records = library.records = {
        kind: _load_records(root, root / "data" / f"{kind}s", kind, validators[kind], findings, articles=library.articles)
        for kind in ("problem", "protocol", "experiment")
    }
    for record, path in records["problem"].values():
        _check_refs(findings, record["source_ids"], source_ids, path + "#/source_ids", "source")
        findings.extend(_duplicate_keys(record["hypotheses"], "id", path + "#/hypotheses", "duplicate_hypothesis"))
        for index, hypothesis in enumerate(record["hypotheses"]):
            _check_refs(findings, hypothesis["source_ids"], source_ids, f"{path}#/hypotheses/{index}/source_ids", "source")
            if not set(hypothesis["source_ids"]).issubset(record["source_ids"]):
                findings.append(_finding("unlisted_hypothesis_source", f"{path}#/hypotheses/{index}/source_ids", "Hypothesis sources must also appear in the problem's source_ids."))
        _check_refs(findings, record["evidence"]["experiment_ids"], records["experiment"], path + "#/evidence/experiment_ids", "experiment")
        for experiment_id in record["evidence"]["experiment_ids"]:
            linked = records["experiment"].get(experiment_id)
            if linked and (linked[0]["status"] != "completed" or record["id"] not in linked[0]["problem_ids"]):
                findings.append(_finding("invalid_problem_evidence", path + "#/evidence/experiment_ids", "Linked experiments must be completed and address this problem."))
    for record, path in records["protocol"].values():
        _check_refs(findings, record["source_ids"], source_ids, path + "#/source_ids", "source")
        _check_refs(findings, record["applicable_problem_ids"], records["problem"], path + "#/applicable_problem_ids", "problem")
        findings.extend(_duplicate_keys(record["measurements"], "key", path + "#/measurements", "duplicate_protocol_measurement"))

    _check_experiments(root, records["experiment"], records["problem"], records["protocol"], findings)
    template_path = root / "templates" / "experiment.json"
    if template_path.exists():
        template = _read_json(root, template_path, findings)
        if template is not None:
            errors = _schema_findings(validators["experiment"], template, "templates/experiment.json")
            findings.extend(errors)
            if not errors:
                if template["status"] != "planned":
                    findings.append(_finding("template_is_not_plan", "templates/experiment.json", "The distributable experiment template must remain an unexecuted plan."))
                findings.extend(_experiment_findings(template, root, "templates/experiment.json", None))
    private_records: RecordMap = {}
    if workspace_root is not None and not findings:
        workspace_root = Path(workspace_root).resolve()
        workspace = workspace_root / ".local"
        private_records = _load_records(workspace_root, workspace / "experiments", "experiment", validators["experiment"], findings, private=True)
        public = records["experiment"]
        for record_id in private_records.keys() & public.keys():
            record, path = private_records[record_id]
            if record["run"]["id"] != public[record_id][0]["run"]["id"]:
                findings.append(_finding("conflicting_public_id", path, "This experiment ID already identifies a different public run."))
        if private_records and not findings:
            _check_experiments(workspace, private_records, records["problem"], records["protocol"], findings, public=public)
    return library, ({} if findings else private_records), sorted(findings, key=lambda item: (item["path"], item["code"], item["message"]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--schema-root", type=Path, help="Load schemas from a trusted base checkout or its schemas directory.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable findings.")
    args = parser.parse_args(argv)
    findings = validate_repository(args.root, schema_root=args.schema_root)
    if args.json:
        print(json.dumps(findings, ensure_ascii=False, indent=2))
    elif findings:
        for finding in findings:
            print(f"{finding['code']}: {finding['path']}: {finding['message']}")
    else:
        print("Record conformance passed. Physical results and independence are not certified.")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
