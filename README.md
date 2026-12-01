# Open PrintLab · 开放打印实验室

从打印现象出发，用来源、可比较的实验和真实反馈，让 3D 打印经验持续积累。

当前阶段先打通用户用自己的 AI 诊断、保存并找回私人反馈、选择记录贡献给社区的流程。用临时测试数据验收这些环节后，再扩充知识库。

同一个仓库包含知识数据、实验协议、Agent Skills、自动校验与 Cloudflare Pages 静态网站。用户使用自己的 AI 工具；本项目不运营独立 AI 服务。项目为初始版本，**没有把模拟样例当成真实打印结果**；实际收录数量由数据和构建产物计算。

## 开始使用

```sh
python3 -m pip install -r requirements.txt
python3 tools/printlab.py check
python3 tools/printlab.py build
```

构建输出在 `dist/`。正式发布使用 `SITE_URL` 或 `build --site-url https://正式域名`，详见 [Cloudflare 部署](docs/deployment.md)。未指定正式域名时生成不可索引的预览。

## 内容随数据自动生长

在 `data/problems/`、`data/protocols/`、`data/experiments/` 增加符合 Schema 的 JSON，构建自动生成独立页面、首页入口、计数、搜索数据、Markdown、JSON、sitemap、llms.txt 与完整 Skill 资料包。无需修改 HTML 或 JS 中的清单。测试会新增一个临时问题并核对所有发现入口。

| 目录 | 职责 |
| --- | --- |
| `data/` | 来源、问题、协议及真实实验的唯一结构化来源 |
| `schemas/` | 严格字段、单位、状态与关联关系 |
| `tools/` | 所有 Agent 共享的校验、构建、打包与草稿命令 |
| `skills/print-diagnose/` | 诊断、实验规划、判读与反馈 |
| `skills/printlab-maintain/` | 按统一契约维护项目 |
| `website/` | 展示模板与渐进增强交互；不维护第二份知识 |
| `evals/` | Agent 行为场景，不等于已完成评测 |
| `tests/` | 数据/治理/构建的可执行回归测试 |

## 用自己的 AI

完整 checkout 中读取对应 `SKILL.md`；或运行 `python3 tools/printlab.py package`，将生成的完整能力包交给支持 Agent Skills 的工具。不要只复制入口文件。发布包带同一版本的规范、资料与工具；安装包不会自动赋予网络、脚本或打印机权限。资料可供只读 AI 使用，操作能力取决于宿主工具。

## 建立一份真实实验

```sh
python3 tools/printlab.py new-experiment --id exp-my-first-test --title '我的第一份对照实验'
```

默认写入被忽略的 `.local/experiments/`。先确认设备、耗材和实际切片设置，再打印和填写观察。优先有效的同盘比较；一盘多个样品仍只是一轮打印。个人记录经用户选择后才公开。首批经验从 A1 mini 起步，数据模型面向社区不同设备和耗材。

## 找回自己的打印记录

在保存记录的项目目录运行以下命令。第二行的 `spool-01` 换成你给这卷耗材起的代号。

```sh
python3 tools/printlab.py validate --local
python3 tools/printlab.py history --problem support-removal --spool spool-01
```

`history` 会先校验私人记录，列出匹配的计划、已完成和中止记录，以及原文件位置、观察摘要和本地订正编号。可以用 `--unit` 指定同一台机器，用 `--printer` 查同型号，用 `--status` 选择状态。未知的设备和料卷只会出现在未限定该条件的查询里。

私人附件的相对路径从 `.local/` 起算，例如记录写 `evidence/run-01/photo.jpg`，文件放入 `.local/evidence/run-01/photo.jpg`。网站和公开资料包只从公共目录构建。使用下载的 Skill 时，在保存私人记录的同一份资料目录查找历史，换版本时保留该目录里的 `.local/`。

## 参与与可信度

阅读 [贡献指南](CONTRIBUTING.md)、[Agent 规则](AGENTS.md)、[治理规范](docs/governance.md)。格式合格、AI 审阅和实际打印复现分别记录。失败、反例和未知必须保留。GitHub 分支保护需要在平台中真正启用；仅有配置文件不代表已强制执行。

代码/Schema/Skill 指令 MIT，原创知识内容 CC BY 4.0；外部来源保留原许可。见 [许可说明](docs/licensing.md)。
