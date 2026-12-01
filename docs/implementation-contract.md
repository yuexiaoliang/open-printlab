# Markdown 知识源与发布约定

## 维护方式的决定

打印用户描述现象，诊断助手从项目知识中找出下一步检查。贡献者直接写 Markdown，网站、搜索和助手分发包使用同一份正文。问题与协议分别放在 `data/problems/` 和 `data/protocols/`，来源集中在 `data/sources.md`。文件名保留已有编号，文首的 YAML 属性保存分类、适用条件和来源编号，正文用一级标题写文章名。原始实验及证据沿用现有格式和订正规则。

文档头采用 GitHub Docs 和 Jekyll 使用的约定，即文件开头两行 `---` 之间的 YAML。引入 ruamel.yaml 读取带注释的属性、行内或分行列表；安全模式会拒绝重复键与未注册的类型标签。此前以 `+++` 包围的 TOML 仍由 Python 标准库读取。[GitHub Docs 写作约定](https://docs.github.com/en/contributing/writing-for-github-docs/using-yaml-frontmatter)

构建端使用 markdown-it-py 解析标题、列表和表格并渲染静态 HTML。引入这个库是为了让网站与校验器对同一篇 Markdown 有一致的理解。关闭原始 HTML 解释，贡献内容仅作为数据读取。前端继续使用静态 HTML、CSS 和 JavaScript。[解析器配置说明](https://markdown-it-py.readthedocs.io/en/latest/security.html)

## 兼容、迁移与回退

1. 先合入能同时读旧 JSON 和 Markdown 的工具、依赖和门禁，再由升级后的目标分支检查迁移内容。两步分别经过原有的维护者审阅。切换到 YAML 文档头也分两步，先发布兼容读取器，再转换文章与模板。迁移时逐篇比较正文和结构化字段；回退时可从对应 Git 版本恢复 TOML 文档头。
2. 将每篇旧指南及协议逐字段转换，核对来源登记的所有字段。一个编号只有一份正式文件，同一份来源登记也只能选择一种格式。Markdown 正文中的可选补充段落原样进入页面和 AI 资料。
3. 网站路径、`catalog.json`、每条记录的 `record.json` 和实验 Schema 延续原契约。新草稿记录所用协议原文件的 SHA-256，历史实验保留创建时的版本和哈希。
4. 回退时先恢复对应版本的知识文件，再回退工具。迁移后的修订先保存其 Markdown 和导出的记录。用现有结构校验、断引用、混合格式重号、坏表格和静态渲染的回归测试验证更改。

## 结构化接口的初始约定

Root: repository checkout. Runtime: Python 3.11+, jsonschema 4.26.0. Static frontend: plain HTML/CSS/JS. No inference service, no fabricated experiments. Chinese-first UI. Canonical JSON uses `schema_version: "1.0.0"`, stable kebab-case IDs, ISO dates, fixed units. Source records are independent from article summaries.

## Canonical data

来源登记导出为数组 `{id,title,url,publisher,accessed_at,license_note}`。旧格式使用 `data/sources.json`。

`data/problems/*.json`: `{schema_version,kind:"problem",id,title,aliases:[],category,summary,symptoms:[],diagnostic_questions:[],hypotheses:[{id,explanation,checks:[],source_ids:[]}],first_checks:[],experiment_ideas:[],scope:{process:"FFF",materials:[],printers:[]},evidence:{level:"reference",experiment_ids:[]},source_ids:[],updated_at,content_license:"CC-BY-4.0"}`. Category is one of `adhesion`, `extrusion`, `surface`, `geometry`, `support`, `motion`. Initial material labels are `PLA`, `PETG`, `TPU`, `any`. Printer labels `any`, `bambu-a1-mini`. Initial problems are reference guidance, never printed/verified cases.

`data/protocols/*.json`: `{schema_version,kind:"protocol",id,title,summary,applicable_problem_ids:[],steps:[],controlled_conditions:[],same_plate:{allowed_conditions:[],separate_run_conditions:[],cautions:[]},measurements:[{key,label,unit,method}],source_ids:[],status:"proposed",content_license:"CC-BY-4.0"}`.

`data/experiments/*.json`: actual community records only; starts empty. Core agent owns its schema and `templates/experiment.json`, must communicate shape to root. Planned records must have no observed results. Completed records need provenance/observations/evidence; hypotheses are not measurements. One run can have several specimens. Stable identifiers, explicit unknown reasons, independent replication links and version snapshots required. Attachments must be relative safe paths or http(s) URLs; report evidence presence, never certify truth.

## Tool interfaces

Core agent provides `tools/validate.py`: `validate_repository(root: pathlib.Path) -> list[dict]` where each finding is `{code,path,message}`; an empty list means conformance. Also export an experiment validation helper if useful. CLI direct execution supports `--root PATH` and returns nonzero for violations. Validate schemas with Draft202012Validator, unknown fields forbidden; cross-file references and status invariants checked. Strict unknown handling belongs in semantic checks as needed.

Root provides `python3 tools/printlab.py {validate,check,build,package,new-experiment}` and deterministic frontend data build.

Website reads `./catalog.json`: `{meta:{name,version,policy_version,knowledge_version,generated_from,repository_url,counts:{problems,protocols,experiments}},problems:[...canonical],protocols:[...canonical],experiments:[],sources:[...canonical]}`. Repository URL can be null; omit unavailable GitHub actions instead of displaying dead links. It must render honestly with zero experiments, searchable/filterable problems, details with source links, protocols, AI usage, contribution draft/export. Use portable relative links for GitHub Pages. Root copies `website/` to `dist/`, writes catalog, Markdown and llms.txt, complete skill downloads.

## Collaboration

Send changes to contracts to root before implementing divergent assumptions. Initial build checks may wait for other owners; do not create duplicate temporary sources to get around them. Content agents may research official primary sources; store links and access dates, do not copy licensed articles/images. No fabricated print photos. Website illustrations may be original SVG diagrams clearly showing concepts.
