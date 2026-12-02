# GitHub 与 Cloudflare Pages 部署

仓库：https://github.com/yuexiaoliang/open-printlab 。网站从 Markdown 指南、方案和公开实验记录静态构建，不需要模型服务、数据库或服务器端密钥。

## 本地构建

```sh
python3 -m pip install -r requirements.txt
python3 tools/printlab.py check
python3 tools/printlab.py build --site-url https://你的正式域名
```

`dist/` 为输出。没有配置正式 `SITE_URL` 时生成 noindex 预览，robots 禁止抓取，不编造域名或 sitemap 地址。发布前必须设置已确认的正式 HTTPS 地址。

## Cloudflare Git 集成（推荐）

1. Cloudflare Workers & Pages → Create application → Pages → Import Git repository，选择本仓库。
2. 生产分支 `main`，Framework preset 为 None。
3. Build command：`python3 -m pip install -r requirements.txt && python3 tools/printlab.py check && python3 tools/printlab.py build`。
4. Build output directory：`dist`。Python 版本设为 3.12。
5. 仅在生产环境设置 `SITE_URL` 为 Cloudflare 实际分配的正式 `.pages.dev` 地址或已绑定自定义域名。预览环境不要设置 `SITE_URL`，保持 noindex。
6. 构建并确认正式 URL、每个问题页、robots、sitemap 和下载包。后续的文章或实验记录提交会重新构建全部内容，无需修改页面源码。

`wrangler.toml` 声明静态输出目录。已有 Git 集成可按 Cloudflare 官方支持用 `wrangler pages deploy dist --project-name open-printlab` 手动发布；不要为方便发布切换或扩权已有账号。首次 Git 授权、选账号与自定义域名是账户配置步骤。

## GitHub 合并保护

首版初始化完成后，在 main 上启用：PR 合并、必需 `repository-check` 与 `policy/gate`，要求更新到最新 main，禁止删除/force push，并避免普通 Agent 获得绕过权限。确认检查来源为本仓库受信任执行者。规则文件存在不意味着平台配置已经生效。

可信 `policy.yml` 只运行目标分支代码与依赖，候选 checkout 作为数据。普通开发由 AI 跟进并合并。[敏感变更](governance.md#变更类型与敏感路径)需维护者核对 PR 的最新提交，在 PR 留言中单独写一行 `PrintLab-Approve: 完整40位HEAD_SHA`。批准只适用于该提交。更新分支后需重新审阅。普通 Agent 不得自行生成或提交这条批准。

维护者与 Agent 如果共享同一个 GitHub 凭证，平台无法识别操作是否出自真人；高权限凭证须由维护者单独掌握。这种批准记录是可审计的责任声明，不是防止管理员修改规则的安全边界。

仓库允许 GitHub 原生自动合并后，负责交付的 AI 可以对目标 PR 使用 `gh pr merge <PR> --auto --merge`。GitHub 在该 PR 满足分支规则后完成合并。如果直接等到检查全部通过，也可以使用普通合并。敏感 PR 的维护者留言仍由可信检查校验。

可信检查按目标分支的 Schema 验证新数据。升级 Schema 时先发布兼容的新规范，再提交采用新格式的数据。

## SEO / GEO

每条数据生成独立 HTML、Markdown、JSON；首页链接、筛选、计数、sitemap、llms.txt 和 Skill 快照随数据重新生成。正文包含来源、证据状态与适用条件。JSON-LD 与可见内容一致，不虚构评分、作者资历、实测结果或发布时间。

上线后可在搜索引擎站长工具验证站点并提交 sitemap。索引和排名不能由配置保证。`llms.txt` 是可选资料入口，不是 Google 搜索或 AI 展示的排名开关。

官方依据：

- https://developers.cloudflare.com/pages/configuration/git-integration/
- https://developers.cloudflare.com/pages/configuration/build-configuration/
- https://developers.cloudflare.com/pages/configuration/headers/
- https://developers.google.com/search/docs/fundamentals/ai-optimization-guide
- https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets
- https://docs.github.com/en/actions/reference/security/secure-use
