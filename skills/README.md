# 仓库内技能

本目录保存两个可分发的项目技能：

- `print-diagnose`：根据来源和设备条件排查 FFF 打印问题，规划小型对照实验并整理结果。
- `printlab-maintain`：审核知识与实验贡献，保留未知、失败和来源边界，维护规范数据。

这些文件是本仓库的一部分。本项目不会自动把它们安装成某个用户的个人技能。

## 日常诊断

在打印项目目录运行 `npx skills add yuexiaoliang/open-printlab --skill print-diagnose`，选择使用的助手。安装后的技能按现象从[官网索引](https://printlab.yuexiaoliang.com/llms.txt)选择指南，在线 Markdown 附有对应的一手来源。直接阅读和讨论不需要构建网站或安装 Python 依赖。

## 离线、实验记录和维护

根目录的 `python3 tools/printlab.py package` 生成两个完整分发包。在 ZIP 内，规范知识和工具在技能的 `references/repository/`。源码仓库中的技能从项目根目录读取同一套资料。离线使用时解压完整文件夹。

在打印项目保存正式实验记录时，使用源码或完整包中的 CLI 和它的 Python 依赖，为 `new-experiment`、`validate --local`、`history` 指定 `--workspace .`。维护者使用 `printlab-maintain` 在目标仓库复核和修改贡献。结构校验、AI 行为评测和实物复验分别报告。
