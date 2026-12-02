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

## 作者和程序各自读取什么

作者使用[贡献指南](../CONTRIBUTING.md)和[文章模板](../templates/problem.md)。文章的标题、摘要、问题原因、检查列表和方案指标从 Markdown 提取。文件名提供稳定编号，类型取自目录。当前格式对应 FFF 工艺、CC BY 4.0 原创知识许可及 1.0.0 版记录 Schema。

校验器使用本地 Schema 核对提取出的字段，再检查来源、实验、协议与问题之间的引用。可信检查使用目标分支的解析器、依赖和 Schema。旧 JSON 文稿在兼容期也要通过相同的字段与引用检查。规则见[治理规范](governance.md)。

## 发布接口

| 入口 | 可读取的内容 |
| --- | --- |
| 网站首页和文章页 | 从 Markdown 生成的静态内容，JavaScript 增强搜索和筛选 |
| `catalog.json` 与每页的 `record.json` | 既有结构化记录，字段由对应 Schema 定义 |
| `llms.txt` | 指向完整 Markdown 阅读版、原始出处和技能包的索引 |
| `skills/print-diagnose/` | skills.sh 安装的诊断指令和助手配置，独立安装时按官网索引取相关文章 |
| `downloads/*.zip` | 含正式 Markdown、来源登记和本地工具的技能快照 |
| `data/experiments/*.json` | 一次运行的计划或报告，适用实验 Schema 及证据校验 |

`python3 tools/printlab.py check` 检查数据、运行回归测试并检查前端脚本语法。`build` 生成静态站，`package` 可以单独生成技能包。生成目录可从公开仓库内容重建；私人实验独立存放在 `.local/`。

线上知识随网站发布。离线 ZIP 固定本次构建的知识与工具版本。实验工具可从 `--workspace` 指定的打印项目读写私人记录和附件，知识与 Schema 始终取自工具指定的资料根目录。默认路径与旧版兼容。迁移和回读步骤见[打印与记录方法](printing-guide.md)。
