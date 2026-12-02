# Open PrintLab · 开放打印实验室

Open PrintLab 是一个中文 FFF / FDM 打印诊断助手。告诉它打印时看到了什么，它会结合机型、耗材和已有证据，帮你决定先查哪里、怎样判断结果。你可以让自己的 AI 使用它，也可以直接在网站或仓库里读同一篇 Markdown 指南。

## 安装到 AI Agent

在你的打印项目目录运行下面的命令，选择当前使用的助手。skills.sh 的命令需要 Node.js 22.20 或更新版本。也可以在[官网首页](https://printlab.yuexiaoliang.com/#agents)复制一段话交给助手安装。

```sh
npx skills add yuexiaoliang/open-printlab --skill print-diagnose
```

装好后，开一个新对话问「双色小字切片后只剩底色，第一步查什么？请给我指南和原始出处。」轻量安装只带诊断指令和助手配置。助手根据现象读取官网索引和对应的 Markdown，文章更新后下次联网查询就能读到。技能指令本身可用 `npx skills update print-diagnose` 更新。[skills.sh 使用说明](https://github.com/vercel-labs/skills#install-a-skill)

断网时可用[离线诊断包](https://printlab.yuexiaoliang.com/downloads/print-diagnose.zip)。解压后，将完整的 `print-diagnose` 文件夹放入助手的技能目录，使用随包提供的固定版本资料。

## 带着打印问题来

例如，遇到“双色小字切片后只剩底色”，先在切片预览里按耗材着色，找到笔画缺失的那一层。如果预览里就没有这段路径，先查文字几何和墙生成方式。如果路径完整而实物缺字，再查换色和出料。[阅读完整排查过程](data/problems/missing-sliced-lettering.md)。

- **自己查指南**　按现象浏览问题。每篇都有优先检查、候选原因、适用条件和来源。[打印问题](data/problems/) · [来源登记](data/sources.md)
- **需要试打时**　选一个能区分原因的小对照，写下怎样判读结果。每份方案标明哪些条件能同盘比较。[实验方案](data/protocols/)

遇到拉丝时，可以先告诉 AI 你已经观察到了什么。

> 我的 A1 mini 打 PETG，两个柱子之间全是细丝。同一盘增加柱子后更明显。我还没记干燥时间，想知道先检查什么，以及看到什么结果再决定调不调回抽。

## 写一篇，AI 和网站都能用

在 Markdown 里直接修改一句排查建议，或复制模板新增指南。用自己的话写，也可以让 AI 按同一套规范起草。提交后，构建会把正文排成网页，把标题、别名和现象放进搜索，并把原文带入诊断技能包。[贡献指南](CONTRIBUTING.md) · [问题模板](templates/problem.md) · [实验方案模板](templates/protocol.md)

问题和方案分别以 `data/problems/*.md` 和 `data/protocols/*.md` 为准。来源在 `data/sources.md` 登记。真实实验的机器设置、测量和附件需要能逐项核对，使用结构化实验记录。参考建议、切片预览观察和实物结果分别标明依据。

## 在本地构建网站

使用 Python 3.11 或更新版本；完整检查还需要 Node.js。

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 tools/printlab.py check
python3 tools/printlab.py build
python3 -m http.server 8000 --bind 127.0.0.1 --directory dist
```

打开 [本地网站](http://127.0.0.1:8000/)。构建同时生成网页、搜索目录、给 AI 的 `llms.txt` 和 `dist/downloads/` 下的完整技能包。正式发布时配置项目域名。[部署说明](docs/deployment.md)

## 保存自己的实验

```sh
python3 tools/printlab.py new-experiment --id exp-my-first-test --title '我的第一份对照实验'
python3 tools/printlab.py validate --local
python3 tools/printlab.py history --problem support-removal --spool spool-01
```

以上命令适用于仓库内的记录。从其他打印项目使用完整工具时，在该项目目录调用工具，给这三个子命令都加上 `--workspace .`。记录写入打印项目的 `.local/experiments/`，附件路径相对 `.local/`。换一份工具后可以继续读取同一个项目。查询时把 `spool-01` 换成自己的料卷代号。一个打印盘计一次运行。[旧记录迁移与打印方法](docs/printing-guide.md)

原创知识内容采用 CC BY 4.0，代码、Schema 和技能指令采用 MIT。[许可](docs/licensing.md) · [项目治理](docs/governance.md)
