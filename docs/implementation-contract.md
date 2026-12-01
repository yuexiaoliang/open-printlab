# Initial implementation contract v0.1.0

Root: repository checkout. Runtime: Python 3.11+, jsonschema 4.26.0. Static frontend: plain HTML/CSS/JS. No inference service, no fabricated experiments. Chinese-first UI. Canonical JSON uses `schema_version: "1.0.0"`, stable kebab-case IDs, ISO dates, fixed units. Source records are independent from article summaries.

## Canonical data

`data/sources.json`: array of `{id,title,url,publisher,accessed_at,license_note}`.

`data/problems/*.json`: `{schema_version,kind:"problem",id,title,aliases:[],category,summary,symptoms:[],diagnostic_questions:[],hypotheses:[{id,explanation,checks:[],source_ids:[]}],first_checks:[],experiment_ideas:[],scope:{process:"FFF",materials:[],printers:[]},evidence:{level:"reference",experiment_ids:[]},source_ids:[],updated_at,content_license:"CC-BY-4.0"}`. Category is one of `adhesion`, `extrusion`, `surface`, `geometry`, `support`, `motion`. Initial material labels are `PLA`, `PETG`, `TPU`, `any`. Printer labels `any`, `bambu-a1-mini`. Initial problems are reference guidance, never printed/verified cases.

`data/protocols/*.json`: `{schema_version,kind:"protocol",id,title,summary,applicable_problem_ids:[],steps:[],controlled_conditions:[],same_plate:{allowed_conditions:[],separate_run_conditions:[],cautions:[]},measurements:[{key,label,unit,method}],source_ids:[],status:"proposed",content_license:"CC-BY-4.0"}`.

`data/experiments/*.json`: actual community records only; starts empty. Core agent owns its schema and `templates/experiment.json`, must communicate shape to root. Planned records must have no observed results. Completed records need provenance/observations/evidence; hypotheses are not measurements. One run can have several specimens. Stable identifiers, explicit unknown reasons, independent replication links and version snapshots required. Attachments must be relative safe paths or http(s) URLs; report evidence presence, never certify truth.

## Tool interfaces

Core agent provides `tools/validate.py`: `validate_repository(root: pathlib.Path) -> list[dict]` where each finding is `{code,path,message}`; an empty list means conformance. Also export an experiment validation helper if useful. CLI direct execution supports `--root PATH` and returns nonzero for violations. Validate schemas with Draft202012Validator, unknown fields forbidden; cross-file references and status invariants checked. Strict unknown handling belongs in semantic checks as needed.

Root provides `python3 tools/printlab.py {validate,check,build,package,new-experiment}` and deterministic frontend data build.

Website reads `./catalog.json`: `{meta:{name,version,policy_version,knowledge_version,generated_from,repository_url,counts:{problems,protocols,experiments}},problems:[...canonical],protocols:[...canonical],experiments:[],sources:[...canonical]}`. Repository URL can be null; omit unavailable GitHub actions instead of displaying dead links. It must render honestly with zero experiments, searchable/filterable problems, details with source links, protocols, AI usage, contribution draft/export. Use portable relative links for GitHub Pages. Root copies `website/` to `dist/`, writes catalog, Markdown and llms.txt, complete skill downloads.

## Collaboration

Send changes to contracts to root before implementing divergent assumptions. Initial build checks may wait for other owners; do not create duplicate temporary sources to get around them. Content agents may research official primary sources; store links and access dates, do not copy licensed articles/images. No fabricated print photos. Website illustrations may be original SVG diagrams clearly showing concepts.
