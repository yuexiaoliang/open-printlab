"""Conformance regression tests. All experiments here are synthetic fixtures.

Fixtures are created in temporary directories; they are not public print data
and are not evidence that any printing experiment has actually been performed.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY / "tools"))
from validate import read_local_history, read_public_library, validate_experiment, validate_repository  # noqa: E402


class ValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="printlab-validation-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        shutil.copytree(REPOSITORY / "schemas", self.root / "schemas")
        for kind in ("problems", "protocols", "experiments"):
            (self.root / "data" / kind).mkdir(parents=True)
        self.sources = [{
            "id": "test-source", "title": "Synthetic test source", "url": "https://example.com/reference",
            "publisher": "Test suite", "accessed_at": "2026-12-01", "license_note": "Synthetic fixture only.",
        }]
        self.problem = {
            "schema_version": "1.0.0", "kind": "problem", "id": "support-removal", "title": "Test problem",
            "aliases": [], "category": "support", "summary": "Synthetic fixture only.", "symptoms": ["Observed test symptom."],
            "diagnostic_questions": ["What changed?"],
            "hypotheses": [{"id": "test-hypothesis", "explanation": "Unconfirmed test hypothesis.", "checks": ["Inspect the evidence."], "source_ids": ["test-source"]}],
            "first_checks": ["Compare the declared conditions."], "experiment_ideas": [],
            "scope": {"process": "FFF", "materials": ["PLA"], "printers": ["bambu-a1-mini"]},
            "evidence": {"level": "reference", "experiment_ids": []}, "source_ids": ["test-source"],
            "updated_at": "2026-12-01", "content_license": "CC-BY-4.0",
        }
        self.protocol = {
            "schema_version": "1.0.0", "kind": "protocol", "id": "support-gap-interface", "title": "Test protocol",
            "summary": "Synthetic fixture only.", "applicable_problem_ids": ["support-removal"],
            "steps": ["Compare a baseline and a candidate."], "controlled_conditions": ["Use the same material."],
            "same_plate": {"allowed_conditions": ["Supported per-object changes."], "separate_run_conditions": ["Shared temperature changes."], "cautions": ["Record cooling and bed-position effects."]},
            "measurements": [{"key": "surface_score", "label": "Test quality score", "unit": "score", "method": "Synthetic 0 to 5 scale."}],
            "source_ids": ["test-source"], "status": "proposed", "content_license": "CC-BY-4.0",
        }
        self.write("data/sources.json", self.sources)
        self.write("data/problems/support-removal.json", self.problem)
        self.write("data/protocols/support-gap-interface.json", self.protocol)
        self.plan = json.loads((REPOSITORY / "templates" / "experiment.json").read_text(encoding="utf-8"))
        self.plan["id"] = "test-plan"
        self.plan["run"]["id"] = "test-run"
        self.plan["title"] = "Synthetic unit-test fixture, not a real print"
        self.plan["provenance"]["submitted_by"] = "test-contributor"

    def write(self, relative: str, value: object) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def save_experiment(self, record: dict) -> None:
        self.write(f"data/experiments/{record['id']}.json", record)

    def codes(self) -> set[str]:
        return {finding["code"] for finding in validate_repository(self.root)}

    def assert_conforms(self) -> None:
        self.assertEqual([], validate_repository(self.root))

    def complete(self, *, record_id: str = "test-completed", operator: str = "test-operator") -> dict:
        record = deepcopy(self.plan)
        record["id"] = record_id
        record["run"]["id"] = record_id + "-run"
        record["status"] = "completed"
        record["provenance"].update({"execution": "physical_print", "physical_operator_id": operator, "printed_at": "2026-11-30T10:00:00Z", "recorded_at": "2026-12-01T00:00:00Z"})
        record["versions"] = {key: {"value": "test-fixture-revision", "unknown_reason": None} for key in record["versions"]}
        relative = f"evidence/{record_id}/result.txt"
        raw = f"Synthetic test fixture only: {record_id}. Not an actual print result.\n".encode()
        target = self.root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        record["attachments"] = [{"id": "fixture-evidence", "kind": "measurement", "path": relative, "sha256": hashlib.sha256(raw).hexdigest(), "description": "Synthetic parser fixture; no physical experiment was performed."}]
        record["observations"] = [{
            "specimen_id": record["run"]["specimens"][0]["id"], "summary": "Synthetic observation solely for testing conformance.",
            "outcome": "inconclusive", "measurements": [{"key": "surface_score", "value": 3, "unit": "score", "unknown_reason": None}],
            "evidence_ids": ["fixture-evidence"],
        }]
        return record

    def test_empty_experiments_and_honest_plan_are_valid(self) -> None:
        self.assert_conforms()
        self.save_experiment(self.plan)
        self.assert_conforms()

    def save_private(self, record: dict) -> None:
        self.write(f".local/experiments/{record['id']}.json", record)

    def test_private_observations_require_their_own_evidence_and_protocol_units(self) -> None:
        record = self.complete()
        self.save_private(record)
        relative = record["attachments"][0]["path"]
        private_evidence = self.root / ".local" / relative
        private_evidence.parent.mkdir(parents=True)
        # The public path contains the right bytes but cannot mask a missing private attachment.
        records, findings = read_local_history(self.root)
        self.assertEqual(records, {})
        self.assertIn("missing_attachment", {f["code"] for f in findings})
        shutil.copyfile(self.root / relative, private_evidence)
        records, findings = read_local_history(self.root)
        self.assertEqual(findings, [])
        self.assertEqual(records[record["id"]][0]["observations"], record["observations"])
        private_evidence.write_bytes(b"changed fixture")
        record["observations"][0]["measurements"][0]["unit"] = "mm"
        self.save_private(record)
        records, findings = read_local_history(self.root)
        self.assertEqual(records, {})
        self.assertTrue({"attachment_hash_mismatch", "measurement_unit"} <= {f["code"] for f in findings})
        self.assert_conforms()

    def test_local_record_can_reference_a_public_run_but_the_public_catalog_is_independent(self) -> None:
        target = self.complete()
        self.save_experiment(target)
        plan = deepcopy(self.plan)
        plan["replication"] = {"of_experiment_id": target["id"], "independence": "not_assessed"}
        self.save_private(plan)
        records, findings = read_local_history(self.root)
        self.assertEqual(findings, [])
        self.assertEqual(list(records), [plan["id"]])
        self.problem["evidence"]["experiment_ids"] = [plan["id"]]
        self.write("data/problems/support-removal.json", self.problem)
        self.assertIn("dangling_reference", self.codes())
        self.assertIn("dangling_reference", {f["code"] for f in read_local_history(self.root)[1]})

    def test_external_workspace_resolves_evidence_inside_its_private_store(self) -> None:
        record = self.complete()
        with tempfile.TemporaryDirectory() as printing_project:
            project = Path(printing_project)
            store = project / ".local"
            record_path = store / "experiments" / (record["id"] + ".json")
            record_path.parent.mkdir(parents=True)
            record_path.write_text(json.dumps(record))
            relative = record["attachments"][0]["path"]
            evidence = store / relative
            evidence.parent.mkdir(parents=True)
            shutil.copyfile(self.root / relative, evidence)
            records, findings = read_local_history(self.root, workspace_root=project)
            self.assertEqual(findings, [])
            self.assertEqual(project / records[record["id"]][1], record_path)
            evidence.unlink()
            _, findings = read_local_history(self.root, workspace_root=project)
            self.assertIn("missing_attachment", {f["code"] for f in findings})
            evidence.symlink_to(self.root / relative)
            _, findings = read_local_history(self.root, workspace_root=project)
            self.assertIn("unsafe_attachment_path", {f["code"] for f in findings})

    def test_relative_evidence_names_are_local_to_their_store_but_raw_bytes_cannot_be_reused(self) -> None:
        public = self.complete(record_id="public-run")
        self.save_experiment(public)
        private = self.complete(record_id="private-run")
        attachment = private["attachments"][0]
        raw = (self.root / attachment["path"]).read_bytes()
        attachment["path"] = public["attachments"][0]["path"]
        local_file = self.root / ".local" / attachment["path"]
        local_file.parent.mkdir(parents=True)
        local_file.write_bytes(raw)
        self.save_private(private)
        self.assertEqual(read_local_history(self.root)[1], [])
        local_file.write_bytes((self.root / attachment["path"]).read_bytes())
        attachment["sha256"] = public["attachments"][0]["sha256"]
        self.save_private(private)
        self.assertIn("reused_physical_evidence", {f["code"] for f in read_local_history(self.root)[1]})
        local_copy = deepcopy(public)
        alternate = local_copy["attachments"][0]
        alternate["path"] = "evidence/original-before-publication.log"
        local_bytes = b"synthetic original before removing private details"
        (self.root / ".local" / alternate["path"]).write_bytes(local_bytes)
        alternate["sha256"] = hashlib.sha256(local_bytes).hexdigest()
        self.save_private(local_copy)
        self.assertIn("reused_physical_evidence", {f["code"] for f in read_local_history(self.root)[1]})

    def test_published_copy_is_one_local_record_and_ids_cannot_hide_a_different_run(self) -> None:
        self.save_private(self.plan)
        self.save_experiment(self.plan)
        records, findings = read_local_history(self.root)
        self.assertEqual(findings, [])
        self.assertEqual(list(records), [self.plan["id"]])
        edited = deepcopy(self.plan)
        edited["run"]["id"] = "another-fixture-run"
        self.save_private(edited)
        self.assertIn("conflicting_public_id", {f["code"] for f in read_local_history(self.root)[1]})
        edited["id"] = "second-fixture"
        edited["run"]["id"] = self.plan["run"]["id"]
        self.save_private(self.plan)
        self.save_private(edited)
        self.assertIn("duplicate_run", {f["code"] for f in read_local_history(self.root)[1]})

    def test_empty_invalid_and_symlinked_private_stores_are_distinct(self) -> None:
        self.assertEqual(read_local_history(self.root), ({}, []))
        self.assertFalse((self.root / ".local").exists())
        self.write(".local/experiments/bad.json", None)
        records, findings = read_local_history(self.root)
        self.assertEqual(records, {})
        self.assertIn("schema", {f["code"] for f in findings})
        self.assert_conforms()
        directory = self.root / ".local" / "experiments"
        shutil.rmtree(directory)
        directory.symlink_to(self.root / "data" / "experiments", target_is_directory=True)
        self.assertIn("unsafe_record_path", {f["code"] for f in read_local_history(self.root)[1]})

    def test_history_cli_filters_known_conditions_and_retains_failures_and_corrections(self) -> None:
        run = self.complete()
        run["status"] = "aborted"
        run["context"]["printer"]["model"] = {"value": "Demo FFF", "unknown_reason": None}
        run["context"]["printer"]["unit_id"] = {"value": "unit-a", "unknown_reason": None}
        run["context"]["material"]["spool_id"] = {"value": "spool-a", "unknown_reason": None}
        self.save_private(run)
        shutil.move(self.root / "evidence", self.root / ".local" / "evidence")
        correction = deepcopy(run)
        correction.update(id="fixture-correction", correction_of=run["id"], notes=["Synthetic correction for a test."])
        self.save_private(correction)
        self.save_private(self.plan)

        def history(*options: str):
            result = subprocess.run(
                [sys.executable, str(REPOSITORY / "tools" / "printlab.py"), "--root", str(self.root), "history", *options],
                capture_output=True, text=True, check=True,
            )
            return json.loads(result.stdout)["records"]

        matched = history("--printer", "demo fff", "--unit", "unit-a", "--spool", "spool-a",
                          "--problem", "support-removal", "--status", "aborted")
        self.assertEqual({r["id"] for r in matched}, {run["id"], correction["id"]})
        old = next(row for row in matched if row["id"] == run["id"])
        self.assertEqual(old["observations"][0]["outcome"], "inconclusive")
        self.assertEqual(old["local_corrections"], [correction["id"]])
        self.assertEqual({row["run_id"] for row in matched}, {run["run"]["id"]})
        self.assertEqual(history("--spool", "another-spool"), [])
        self.assertEqual(history("--status", "planned")[0]["id"], self.plan["id"])

    def test_unknown_fields_rejected_in_every_record_kind(self) -> None:
        for path, base in (
            ("data/sources.json", self.sources),
            ("data/problems/support-removal.json", self.problem),
            ("data/protocols/support-gap-interface.json", self.protocol),
            ("data/experiments/test-plan.json", self.plan),
        ):
            with self.subTest(path=path):
                candidate = deepcopy(base)
                (candidate[0] if isinstance(candidate, list) else candidate)["unreviewed_field"] = True
                self.write(path, candidate)
                self.assertIn("schema", self.codes())
                self.write(path, base)

    def test_nested_unknown_field_is_rejected(self) -> None:
        self.plan["context"]["printer"]["silently_inferred_nozzle"] = 0.4
        self.save_experiment(self.plan)
        self.assertIn("schema", self.codes())

    def test_non_json_files_cannot_hide_in_canonical_record_directories(self) -> None:
        for folder in ("problems", "protocols", "experiments"):
            with self.subTest(folder=folder):
                path = self.root / "data" / folder / "unvalidated.py"
                path.write_text("This is test data and must never be executed.\n", encoding="utf-8")
                self.assertIn("unexpected_data_file", self.codes())
                path.unlink()
        (self.root / "data" / "experiments" / ".gitkeep").write_text("", encoding="utf-8")
        self.assert_conforms()

    def test_trusted_schema_root_rejects_candidate_schema_weakening(self) -> None:
        candidate_path = self.root / "schemas" / "experiment.schema.json"
        schema = json.loads(candidate_path.read_text(encoding="utf-8"))
        schema["additionalProperties"] = True
        candidate_path.write_text(json.dumps(schema), encoding="utf-8")
        self.plan["unreviewed_field"] = "This must not become valid in trusted CI."
        self.save_experiment(self.plan)
        findings = validate_repository(self.root, schema_root=REPOSITORY)
        self.assertIn("schema", {item["code"] for item in findings})
        findings = validate_repository(self.root, schema_root=REPOSITORY / "schemas")
        self.assertIn("schema", {item["code"] for item in findings})

    def test_trusted_schema_directory_is_supported(self) -> None:
        self.save_experiment(self.plan)
        self.assertEqual([], validate_repository(self.root, schema_root=REPOSITORY / "schemas"))

    def test_unknowns_require_reasons_and_known_values_do_not_have_them(self) -> None:
        cases = (
            ({"value": None, "unknown_reason": None}, "unknown_without_reason"),
            ({"value": "A1 mini", "unknown_reason": "Guessed"}, "known_with_unknown_reason"),
            ({"value": "unknown", "unknown_reason": None}, "placeholder_as_fact"),
        )
        for cell, code in cases:
            with self.subTest(cell=cell):
                candidate = deepcopy(self.plan)
                candidate["context"]["printer"]["model"] = cell
                self.save_experiment(candidate)
                self.assertIn(code, self.codes())

    def test_bad_dates_and_dangling_sources_are_rejected(self) -> None:
        self.sources[0]["accessed_at"] = "2026-02-31"
        self.write("data/sources.json", self.sources)
        self.assertIn("schema", self.codes())
        self.sources[0]["accessed_at"] = "2026-12-01"
        self.write("data/sources.json", self.sources)
        self.problem["source_ids"] = ["missing-source"]
        self.write("data/problems/support-removal.json", self.problem)
        self.assertIn("dangling_reference", self.codes())

    def test_markdown_guides_obey_the_same_schema_and_references(self) -> None:
        text = (REPOSITORY / "templates/problem.md").read_text().replace("YYYY-MM-DD", "2026-12-01")
        text = text.replace("source-id", "test-source")
        path = self.root / "data/problems/markdown-guide.md"
        path.write_text(text)
        self.assert_conforms()
        for old, new, code in (
            ('evidence: reference', 'evidence: verified', "schema"),
            ('materials: [any]', 'materials: [unregistered]', "schema"),
            ('sources: [test-source]', 'sources: [missing]', "dangling_reference"),
            ("## 如何识别", "## 错别字", "invalid_markdown"),
            ('category: surface', 'other: true\ncategory: surface', "invalid_markdown"),
            ('evidence: reference', 'evidence: reference\nevidence: reference', "invalid_markdown"),
            ("编号 `cause-id`", "省略编号", "invalid_markdown"),
        ):
            with self.subTest(old=old, new=new):
                path.write_text(text.replace(old, new))
                self.assertIn(code, self.codes())
        path.unlink()
        path.symlink_to(REPOSITORY / "templates/problem.md")
        self.assertIn("unsafe_record_path", self.codes())

    def test_yaml_and_legacy_toml_front_matter_give_the_same_record(self) -> None:
        template = (REPOSITORY / "templates/problem.md").read_text()
        body = "\n# " + template.split("\n# ", 1)[1].replace("source-id", "test-source")
        toml = """+++
category = "surface"
aliases = ["现象: 示例", "---"]
materials = ["PLA", "PETG"]
printers = ["any"]
evidence = "reference"
updated_at = "2026-12-01"
sources = ["test-source"]
+++
"""
        yaml = """---
category: surface
aliases:
  - '现象: 示例'
  - |-
    ---
materials: [PLA, PETG]  # 适用材料
printers: [any]
evidence: reference
updated_at: 2026-12-01
sources:
  - test-source
---
"""
        path = self.root / "data/problems/format-test.md"
        path.write_text(toml + body)
        original, _ = read_public_library(self.root).records["problem"][path.stem]
        path.write_text(yaml + body)
        converted, _ = read_public_library(self.root).records["problem"][path.stem]
        self.assertEqual(converted, original)
        self.assertEqual(converted["aliases"], ["现象: 示例", "---"])

    def test_invalid_yaml_is_reported_at_the_article_path(self) -> None:
        template = (REPOSITORY / "templates/protocol.md").read_text()
        body = "\n# " + template.split("\n# ", 1)[1]
        path = self.root / "data/protocols/invalid-header.md"
        for header in ("- item\n---", "123: value\n---", "sources: [broken\n---",
                       "status: !unknown proposed\n---", "status: proposed\n+++"):
            with self.subTest(header=header):
                path.write_text("---\n" + header + "\n" + body)
                self.assertTrue(any(f["code"] == "invalid_markdown" and f["path"] == "data/protocols/invalid-header.md"
                                    for f in validate_repository(self.root)))

    def test_markdown_tables_reject_wrong_units_and_lost_columns(self) -> None:
        text = (REPOSITORY / "templates/protocol.md").read_text().replace("problem-id", self.problem["id"])
        text = text.replace("source-id", "test-source")
        path = self.root / "data/protocols/markdown-protocol.md"
        path.write_text(text)
        self.assert_conforms()
        for old, new, code in (
            ("| category |", "| unsupported |", "schema"),
            ("| category |", "| category | extra |", "invalid_markdown"),
            ("| category |", "|", "invalid_markdown"),
        ):
            with self.subTest(new=new):
                path.write_text(text.replace(old, new))
                self.assertIn(code, self.codes())

    def test_source_registry_must_be_unique_and_have_valid_markdown_rows(self) -> None:
        md = self.root / "data/sources.md"
        text = ("# 来源登记\n\n| 编号 | 标题 | 网址 | 发布方 | 访问日期 | 权利说明 |\n"
                "| --- | --- | --- | --- | --- | --- |\n"
                "| test-source | 临时来源 | https://example.com | Test | 2026-12-01 | 测试 |\n")
        md.write_text(text)
        self.assertIn("duplicate_source_registry", self.codes())
        (self.root / "data/sources.json").unlink()
        self.assert_conforms()
        for old, new, code in (
            ("https://example.com", "file:///sample", "unsafe_source_url"),
            ("2026-12-01", "2026-02-31", "schema"),
            ("| 测试 |", "| 多余列 | 测试 |", "invalid_markdown"),
        ):
            with self.subTest(new=new):
                md.write_text(text.replace(old, new))
                self.assertIn(code, self.codes())

    def test_duplicate_json_keys_and_nonfinite_numbers_are_rejected(self) -> None:
        file_path = self.root / "data" / "experiments" / "test-plan.json"
        for raw in ('{"id":"one","id":"two"}', '{"value":NaN}', '{"value":Infinity}', '{"value":1e999}'):
            with self.subTest(raw=raw):
                file_path.write_text(raw, encoding="utf-8")
                self.assertIn("invalid_json", self.codes())

    def test_sources_require_safe_http_urls(self) -> None:
        for value in ("javascript:alert(1)", "file:///etc/passwd", "https://name:secret@example.com/data"):
            with self.subTest(value=value):
                self.sources[0]["url"] = value
                self.write("data/sources.json", self.sources)
                self.assertIn("unsafe_source_url", self.codes())

    def test_plans_cannot_contain_observed_results(self) -> None:
        record = self.complete()
        record["status"] = "planned"
        self.save_experiment(record)
        self.assertIn("schema", self.codes())

    def test_completed_records_need_observations_and_evidence(self) -> None:
        record = deepcopy(self.plan)
        record["status"] = "completed"
        self.save_experiment(record)
        self.assertIn("schema", self.codes())

    def test_complete_fixture_conforms_but_is_not_physical_truth(self) -> None:
        record = self.complete()
        self.save_experiment(record)
        self.assert_conforms()

    def test_completed_records_need_actual_version_snapshots(self) -> None:
        record = self.complete()
        record["versions"]["tool_revision"] = {"value": None, "unknown_reason": "Not recorded."}
        self.save_experiment(record)
        self.assertIn("missing_version_snapshot", self.codes())

    def test_measurements_must_match_protocol_units_and_types(self) -> None:
        base = self.complete()
        for changes, code in (({"unit": "g"}, "measurement_unit"), ({"value": True}, "measurement_type"), ({"key": "unplanned_metric"}, "measurement_set")):
            with self.subTest(changes=changes):
                candidate = deepcopy(base)
                candidate["observations"][0]["measurements"][0].update(changes)
                self.save_experiment(candidate)
                self.assertIn(code, self.codes())

    def test_unmeasured_protocol_metric_requires_explicit_reason(self) -> None:
        record = self.complete()
        metric = record["observations"][0]["measurements"][0]
        metric.update({"value": None, "unknown_reason": "The sample detached; no score can be measured."})
        record["observations"][0]["outcome"] = "failed"
        self.save_experiment(record)
        self.assert_conforms()

    def test_evidence_must_resolve_to_actual_observation_attachment(self) -> None:
        record = self.complete()
        record["observations"][0]["evidence_ids"] = ["does-not-exist"]
        self.save_experiment(record)
        self.assertIn("dangling_evidence", self.codes())
        record["observations"][0]["evidence_ids"] = ["fixture-evidence"]
        record["attachments"][0]["kind"] = "gcode"
        self.save_experiment(record)
        self.assertIn("non_observational_evidence", self.codes())

    def test_completed_run_reports_all_specimens_including_failures(self) -> None:
        record = self.complete()
        specimen = deepcopy(record["run"]["specimens"][0])
        specimen["id"] = "candidate-b"
        specimen["label"] = "Second specimen"
        record["run"]["specimens"].append(specimen)
        self.save_experiment(record)
        self.assertIn("unreported_specimen", self.codes())
        observation = deepcopy(record["observations"][0])
        observation["specimen_id"] = "candidate-b"
        record["observations"].append(observation)
        self.save_experiment(record)
        self.assert_conforms()

    def test_shared_temperature_cannot_be_a_per_specimen_override(self) -> None:
        self.plan["run"]["specimens"][0]["overrides"] = [{"key": "nozzle_temperature", "value": 210, "unit": "°C", "unknown_reason": None}]
        self.save_experiment(self.plan)
        self.assertIn("shared_setting_override", self.codes())
        self.plan["run"]["specimens"][0]["overrides"] = [{"key": "support_top_z_gap", "value": 0.2, "unit": "mm", "unknown_reason": None}]
        self.save_experiment(self.plan)
        self.assert_conforms()

    def test_setting_units_and_mandatory_shared_conditions(self) -> None:
        self.plan["run"]["shared_settings"][0]["unit"] = "mm"
        self.save_experiment(self.plan)
        self.assertIn("setting_unit", self.codes())
        self.plan["run"]["shared_settings"] = [item for item in self.plan["run"]["shared_settings"] if item["key"] != "nozzle_temperature"]
        self.save_experiment(self.plan)
        self.assertIn("missing_shared_setting", self.codes())

    def test_unsafe_attachment_paths_are_rejected(self) -> None:
        base = self.complete()
        unsafe_paths = ("../outside.txt", "%2e%2e/outside.txt", "%252e%252e/outside.txt", "/etc/passwd", "//evil.example/file", "C:\\secret.txt", ".local/private.json", "evidence/../private.txt", "javascript:alert(1)", "https://user:password@example.com/photo.jpg")
        for value in unsafe_paths:
            with self.subTest(path=value):
                record = deepcopy(base)
                record["attachments"][0]["path"] = value
                self.save_experiment(record)
                self.assertIn("unsafe_attachment_path", self.codes())

    def test_symlink_escape_is_rejected(self) -> None:
        record = self.complete()
        target = self.root / "evidence" / "external.txt"
        target.symlink_to(Path(tempfile.gettempdir()) / "printlab-not-in-repository.txt")
        record["attachments"][0]["path"] = "evidence/external.txt"
        self.save_experiment(record)
        self.assertIn("unsafe_attachment_path", self.codes())

    def test_internal_attachment_symlink_is_rejected(self) -> None:
        record = self.complete()
        original = self.root / record["attachments"][0]["path"]
        alias = self.root / "evidence" / "alias.txt"
        alias.symlink_to(original)
        record["attachments"][0]["path"] = "evidence/alias.txt"
        self.save_experiment(record)
        self.assertIn("unsafe_attachment_path", self.codes())

    def test_empty_symlink_data_directory_is_rejected(self) -> None:
        experiment_directory = self.root / "data" / "experiments"
        experiment_directory.rmdir()
        target = self.root / "empty-uncontrolled-directory"
        target.mkdir()
        experiment_directory.symlink_to(target, target_is_directory=True)
        self.assertIn("unsafe_record_path", self.codes())

    def test_internal_canonical_record_symlink_is_rejected(self) -> None:
        target = self.root / "private-plan.json"
        target.write_text(json.dumps(self.plan), encoding="utf-8")
        alias = self.root / "data" / "experiments" / "test-plan.json"
        alias.symlink_to(target)
        self.assertIn("unsafe_record_path", self.codes())

    def test_local_evidence_existence_and_hash_are_checked(self) -> None:
        record = self.complete()
        record["attachments"][0]["sha256"] = "0" * 64
        self.save_experiment(record)
        self.assertIn("attachment_hash_mismatch", self.codes())
        record["attachments"][0]["path"] = "evidence/missing.txt"
        self.save_experiment(record)
        self.assertIn("missing_attachment", self.codes())

    def test_duplicate_run_is_not_another_replication(self) -> None:
        first = self.complete(record_id="original-print")
        second = self.complete(record_id="second-print", operator="another-operator")
        second["run"]["id"] = first["run"]["id"]
        second["replication"] = {"of_experiment_id": first["id"], "independence": "different_operator_declared"}
        self.save_experiment(first)
        self.save_experiment(second)
        self.assertIn("duplicate_run", self.codes())
        self.assertIn("replication_same_run", self.codes())

    def test_declared_independence_requires_a_different_operator(self) -> None:
        first = self.complete(record_id="original-print")
        second = self.complete(record_id="second-print")
        second["replication"] = {"of_experiment_id": first["id"], "independence": "different_operator_declared"}
        self.save_experiment(first)
        self.save_experiment(second)
        self.assertIn("replication_same_operator", self.codes())
        second["provenance"]["physical_operator_id"] = "different-operator"
        self.save_experiment(second)
        self.assert_conforms()

    def test_reused_evidence_is_not_a_new_run(self) -> None:
        first = self.complete(record_id="original-print")
        second = self.complete(record_id="second-print")
        second["attachments"] = deepcopy(first["attachments"])
        self.save_experiment(first)
        self.save_experiment(second)
        self.assertIn("reused_physical_evidence", self.codes())

    def test_append_correction_retains_evidence_regardless_of_file_order(self) -> None:
        original = self.complete(record_id="z-original-print")
        correction = deepcopy(original)
        correction["id"] = "a-appended-correction"
        correction["correction_of"] = original["id"]
        correction["notes"] = ["Corrected explanation; the original raw evidence is retained."]
        self.save_experiment(original)
        self.save_experiment(correction)
        self.assert_conforms()
        correction["attachments"][0]["description"] = "Changing explanatory text does not rewrite raw bytes."
        self.save_experiment(correction)
        self.assert_conforms()
        correction["attachments"][0]["id"] = "rewritten-attachment"
        correction["observations"][0]["evidence_ids"] = ["rewritten-attachment"]
        self.save_experiment(correction)
        self.assertIn("correction_drops_evidence", self.codes())

    def test_replication_cycles_and_missing_targets_are_rejected(self) -> None:
        first = self.complete(record_id="first-print")
        second = self.complete(record_id="second-print")
        first["replication"] = {"of_experiment_id": second["id"], "independence": "same_operator"}
        second["replication"] = {"of_experiment_id": first["id"], "independence": "same_operator"}
        self.save_experiment(first)
        self.save_experiment(second)
        self.assertIn("reference_cycle", self.codes())
        first["replication"]["of_experiment_id"] = "missing-target"
        self.save_experiment(first)
        self.assertIn("dangling_reference", self.codes())

    def test_planned_replication_must_not_claim_independence(self) -> None:
        original = self.complete(record_id="original-print")
        self.save_experiment(original)
        self.plan["replication"] = {"of_experiment_id": original["id"], "independence": "different_operator_declared"}
        self.save_experiment(self.plan)
        self.assertIn("premature_independence", self.codes())
        self.plan["replication"]["independence"] = "not_assessed"
        self.save_experiment(self.plan)
        self.assert_conforms()

    def test_draft_helper_rejects_non_json_native_numbers(self) -> None:
        self.plan["context"]["printer"]["nozzle_diameter_mm"] = {"value": float("nan"), "unknown_reason": None}
        findings = validate_experiment(self.plan, self.root)
        self.assertIn("invalid_json", {item["code"] for item in findings})


if __name__ == "__main__":
    unittest.main()
