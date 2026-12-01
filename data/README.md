# 可追溯的知识与实验

- `sources.json`：一手来源的独立清单，包括 URL、发布方、访问日期和权利说明。
- `problems/`：原创中文排查条目。目前全部为 `reference`，来源支持排查方向，不代表已在本项目机器上验证。
- `protocols/`：待验证的实验协议。目前全部为 `proposed`。
- `experiments/`：仅存放按 schema 整理的真实社区实验记录。初始版本没有实验 JSON 文件。

网站、下载包和 AI 参考材料都应由这些规范数据生成。不要在展示目录另写一套知识或结果。

修改时先读 `AGENTS.md`、`docs/governance.md` 和相应 schema，再运行 `python3 tools/printlab.py check`。检查不能证明外部来源仍可访问或原始附件真实；检索、格式检查与实物复验应分别说明。
