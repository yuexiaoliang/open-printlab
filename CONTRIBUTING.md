# 参与贡献

先阅读 [Agent 规则](AGENTS.md)、[治理规范](docs/governance.md)、[许可](docs/licensing.md)。可使用任意 AI 工具，最终成果必须通过相同检查。

## 简单参与

在网站填写问题报告，下载 Markdown 后提交到 GitHub Issue。请提供现象、机器、材料、已尝试的操作与真实照片；不知道的信息直接写未知。网站表单不上传、不代表提交成功。也可以使用仓库 Issue Forms。

## Agent / Git 工作流

1. 从 main 新建独立分支。一次 PR 完成一个目标，填写 PR 模板。
2. 使用 `skills/printlab-maintain/SKILL.md`，按 Schema 新增数据。
3. 运行 `python3 tools/printlab.py new-experiment --id exp-your-id --title '实验标题'`，草稿默认在被忽略的 `.local/experiments/`。
4. 补齐计划与真实结果。选定公开内容后才将记录及有权分享的附件放入 `data/experiments/`。
5. 运行 `python3 tools/printlab.py check`。不要修改规则来消除报错。
6. 提交 PR，注明实际执行的检查、证据来源、仍未知的条件和是否改变推荐。

新增问题/协议会自动进入静态页面、搜索、Markdown 与 sitemap，无需修改前端源码。没有真实打印的条目只能保持参考或计划状态。

## 原始记录订正

保留原记录，新建订正记录并链接原 ID；修改或删除已有原始实验必须经过受保护流程。不得把一次打印拆成多个独立复现，也不得删除失败结果来提高成功率。

## 规则变更

规范与工具变更请独立提交，说明必要性、对旧数据的影响、迁移/回退和验证。维护者应审核当前 commit；提交新版本后需重新确认。具体门禁见 `docs/governance.md`。
