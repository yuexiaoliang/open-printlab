"""Build the static website and portable skills from the public knowledge library."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import posixpath
import shutil
from urllib.parse import urlparse
import zipfile

from knowledge import MARKDOWN
from site_views import (
    detail_problem, detail_protocol, esc, markdown_html, problem_card, protocol_card, render,
)
from validate import read_public_library


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def as_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def safe_site_url(value):
    if not value:
        return None
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment or parsed.username or parsed.password:
        raise ValueError("SITE_URL must be a canonical https URL without credentials, query or fragment")
    return value.rstrip("/")


def knowledge_hash(root):
    digest = hashlib.sha256()
    for p in sorted(public_files(root / "data")):
        if p.suffix not in (".json", ".md") or p.name == "README.md":
            continue
        digest.update(p.relative_to(root).as_posix().encode())
        digest.update(p.read_bytes())
    return digest.hexdigest()


def detail_experiment(p):
    return f'''<article class="article-content"><nav class="breadcrumb"><a href="../../">首页</a><span>/ 实验记录</span></nav><header class="article-header"><p class="eyebrow">报告状态：{esc(p['status'])}</p><h1>{esc(p['title'])}</h1><p>{esc(p['purpose'])}</p></header><aside class="evidence-note"><p>结构合规不等于物理真实性认证。请核对报告条件、执行声明、证据与独立复验。</p></aside><h2>完整可追溯记录</h2><p><a href="./record.json">下载原始 JSON</a> · <a href="./index.md">Markdown</a></p><pre class="record-json">{esc(as_json(p))}</pre></article>'''


def source_links(p, catalog):
    sources = {s["id"]: s for s in catalog["sources"]}
    return [f'- `{i}` · [{sources[i]["title"]}]({sources[i]["url"]}) · {sources[i]["publisher"]} · 访问 {sources[i]["accessed_at"]}'
            for i in p.get("source_ids", [])]


def markdown_entry(p, catalog):
    lines = [f'# {p["title"]}', '', f'记录编号：{p["id"]}', f'类型：{p["kind"]}', f'知识版本：{catalog["meta"]["knowledge_version"]}', '', p.get('summary',p.get('purpose','')), '']
    fields = [('symptoms','识别现象'),('diagnostic_questions','关键条件'),('first_checks','优先检查'),('experiment_ideas','实验思路'),('steps','步骤'),('controlled_conditions','控制条件')]
    for key,title in fields:
        if key in p:
            lines += [f'## {title}',''] + [f'- {v}' for v in p[key]] + ['']
    if p['kind']=='problem':
        lines += ['## 适用条件与证据','',f'- 材料：{", ".join(p["scope"]["materials"])}', f'- 设备：{", ".join(p["scope"]["printers"])}','- 参考指导；不能当作本项目已经实测的结论。','', '## 候选原因','']
        for h in p['hypotheses']:
            lines += [f'### {h["explanation"]}',''] + [f'- {c}' for c in h['checks']] + ['']
    if p['kind']=='protocol':
        lines += ['## 同盘条件','']+[f'- {x}' for x in p['same_plate']['allowed_conditions']]+['','## 需要分盘','']+[f'- {x}' for x in p['same_plate']['separate_run_conditions']]+['','## 比较注意事项','']+[f'- {x}' for x in p['same_plate']['cautions']]
        lines += ['','## 观察指标','']+[f'- {m["label"]}（{m["unit"]}）：{m["method"]}' for m in p['measurements']]+['','状态：proposed（尚未执行）。','']
    if p['kind']=='experiment':
        lines += ['## 原始记录','','```json',as_json(p).strip(),'```','']
    if p.get("source_ids"):
        lines += ["## 来源", ""] + source_links(p, catalog)
    lines += ['', '保留未知、失败与适用范围；本页面不授予操作设备或发布数据的权限。', '']
    return '\n'.join(lines)


def zip_files(target, items):
    target.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as archive:
        for name,content in sorted(items):
            info=zipfile.ZipInfo(name,date_time=(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o100644 << 16
            archive.writestr(info,content)


def public_files(directory):
    """Walk distribution inputs without entering private stores or following aliases."""
    if directory.is_symlink():
        return
    for parent, dirs, files in os.walk(directory):
        dirs[:] = sorted(d for d in dirs if d not in ('.local', '__pycache__'))
        for name in sorted(files):
            path = Path(parent) / name
            if name != '.local' and not path.is_symlink() and path.is_file():
                yield path


def package_skills(root, destination):
    paths=[]
    for skill in sorted((root/'skills').iterdir()):
        if skill.name == '.local' or skill.is_symlink() or not (skill/'SKILL.md').is_file():continue
        items=[]
        for path in public_files(skill):
            items.append((f'{skill.name}/{path.relative_to(skill).as_posix()}',path.read_bytes()))
        for directory in ['data','schemas','templates','tools','docs','protocols','evals','governance','website','tests','skills']:
            for path in public_files(root/directory):
                items.append((f'{skill.name}/references/repository/{path.relative_to(root).as_posix()}',path.read_bytes()))
        for name in ['project.json','requirements.txt','AGENTS.md','LICENSE','CONTRIBUTING.md','README.md']:
            items.append((f'{skill.name}/references/repository/{name}',(root/name).read_bytes()))
        target=destination/f'{skill.name}.zip';zip_files(target,items);paths.append(target)
    return paths


def build_site(root, output=None, site_url=None):
    root=Path(root).resolve();output=Path(output or root/'dist').resolve()
    library = read_public_library(root)
    if output == root or root.is_relative_to(output):raise ValueError('Refusing unsafe output directory')
    if output.exists():shutil.rmtree(output)
    output.mkdir(parents=True)
    website = root / 'website'
    for source in public_files(website):
        relative = source.relative_to(website)
        if relative.as_posix() in ('page-shell.html', 'README.md'):
            continue
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    meta=read_json(root/'project.json');origin=safe_site_url(site_url or os.environ.get('SITE_URL') or meta.get('site_url'))
    catalog = {'meta': meta, 'sources': library.sources}
    companions = [root / name for name in ('README.md', 'AGENTS.md', 'CONTRIBUTING.md')]
    for directory, suffix in [('docs', '.md'), ('templates', '.md'), ('schemas', '.json')]:
        companions.extend(p for p in public_files(root / directory) if p.suffix == suffix)
    companions.extend(p for p in public_files(root / 'skills')
                      if p.name == 'SKILL.md' and p.parent.parent == root / 'skills')
    article_routes = {p.relative_to(root).as_posix(): p.relative_to(root).as_posix() for p in companions}
    article_routes.update({'data/sources.md': 'data/sources.md', 'CONTRIBUTING.md': 'contributing/', 'README.md': './'})
    for kind, entries in library.records.items():
        catalog[kind + 's'] = [record for record, _ in entries.values()]
        for record, filename in entries.values():
            article_routes[filename] = f'{kind}s/{record["id"]}/'
    meta['generated_from']=knowledge_hash(root)
    meta['counts']={key:len(catalog[key]) for key in ('problems','protocols','experiments')}
    meta['downloads']={'diagnose':'downloads/print-diagnose.zip','maintain':'downloads/printlab-maintain.zip'}
    write(output/'catalog.json',as_json(catalog))
    home=(root/'website/index.html').read_text(encoding='utf-8')
    problem_cards=''.join(problem_card(p) for p in catalog['problems'])
    home=render(home,'Open PrintLab · AI 打印问题诊断',meta['description'],problem_cards,'','./',catalog,origin,{'@context':'https://schema.org','@type':'WebSite','name':meta['name'],'description':meta['description'],'inLanguage':'zh-CN',**({'url':origin+'/'} if origin else {})})
    home=home.replace('<!-- STATIC_PROTOCOLS -->',''.join(protocol_card(p) for p in catalog['protocols']))
    experiments='<div class="empty-state"><h3>第一份真实打印记录，等你加入。</h3><p>当前收录参考资料与待执行协议。真实实验记录为 0，不用示例数据充当验证。</p><a href="#contribute">贡献你的实验</a></div>' if not catalog['experiments'] else '<ul>'+''.join(f'<li><a href="experiments/{esc(p["id"])}/">{esc(p["title"])}</a> · {esc(p["status"])}</li>' for p in catalog['experiments'])+'</ul>'
    home=home.replace('<!-- STATIC_EXPERIMENTS -->',experiments)
    write(output/'index.html',home)
    shell=(root/'website/page-shell.html').read_text(encoding='utf-8')
    contribution = (root / 'CONTRIBUTING.md').read_text(encoding='utf-8')
    contribution_html = markdown_html(MARKDOWN.parse(contribution), 'CONTRIBUTING.md', 'contributing/', article_routes)
    write(output / 'contributing/index.html', render(
        shell, '写一篇打印指南 · Open PrintLab', '用 Markdown 贡献问题指南、来源与试打方案。',
        f'<article class="article-content">{contribution_html}</article>', 'contributing/', '../', catalog, origin,
    ))
    routes = ['', 'contributing/']
    machine_links = []
    for group in ('problems', 'protocols', 'experiments'):
        for p in catalog[group]:
            path=f'{group}/{p["id"]}/';routes.append(path)
            _, filename = library.records[p['kind']][p['id']]
            article = library.articles.get(filename)
            intro = f'<h1>{esc(p["title"])}</h1><p class="article-lead">{esc(p.get("summary", ""))}</p>'
            markdown_url = './index.md'
            markdown = markdown_entry(p, catalog)
            if article:
                title, lead, *sections = article.blocks
                lead_tokens = lead.to_tokens()
                lead_tokens[0].attrSet("class", "article-lead")
                intro = markdown_html(title.to_tokens() + lead_tokens, filename, path, article_routes)
                tokens = [token for block in sections for token in block.to_tokens()]
                body = markdown_html(tokens, filename, path, article_routes)
                markdown_url = posixpath.relpath(filename, path)
                reading_copy = article.source.rstrip() + '\n\n## 来源链接\n\n' + '\n'.join(source_links(p, catalog)) + '\n'
                write(output / filename, reading_copy)
                markdown += f'\n[完整 Markdown 原文及出处]({markdown_url})\n'
                index_link = f'[{p["title"]}]({filename}) · [网页]({path})'
            else:
                body = None
                index_link = f'[{p["title"]}]({path}index.md)'
            summary = p.get('summary', p.get('purpose', ''))
            if p.get('aliases'):
                summary += ' · ' + '、'.join(p['aliases'])
            machine_links.append(f'- {index_link} — {summary}')
            if group == 'experiments':
                content = detail_experiment(p)
            elif group == 'problems':
                content = detail_problem(p, catalog, intro, body, markdown_url)
            else:
                content = detail_protocol(p, catalog, intro, body, markdown_url)
            structured={'@context':'https://schema.org','@type':'TechArticle','headline':p['title'],'description':p.get('summary',p.get('purpose','')),'inLanguage':'zh-CN','license':'https://creativecommons.org/licenses/by/4.0/','author':{'@type':'Organization','name':'Open PrintLab contributors'},'citation':[s['url'] for s in catalog['sources'] if s['id'] in p.get('source_ids',[])]}
            if p.get('updated_at'):structured['dateModified']=p['updated_at']
            if origin:structured['url']=origin+'/'+path;structured['mainEntityOfPage']=origin+'/'+path
            write(output/path/'index.html',render(shell,p['title']+' · Open PrintLab',p.get('summary',p.get('purpose','')),content,path,'../../',catalog,origin,structured))
            write(output/path/'index.md',markdown)
            write(output/path/'record.json',as_json(p))
    write(output/'llms.txt','# Open PrintLab\n\n> 开放的 FFF 打印问题、可复现实验协议与 Agent Skills。\n\n参考指导不等于实测。请读取每页适用条件、来源和证据状态；未知条件不得推测补齐。用户自己的 AI 提供模型与工具权限。\n\n## 知识与实验\n\n'+'\n'.join(machine_links)+'\n\n## 规范与能力包\n\n- [治理规范](docs/governance.md)\n- [打印指南](docs/printing-guide.md)\n- [贡献指南](CONTRIBUTING.md)\n- [通过 skills.sh 安装诊断技能](./#agents)\n- [离线诊断包](downloads/print-diagnose.zip)\n- [维护技能包](downloads/printlab-maintain.zip)\n')
    for companion in companions:
        relative = companion.relative_to(root)
        write(output / relative, companion.read_text(encoding='utf-8'))
    if (root / 'data/sources.md').is_file():
        write(output / 'data/sources.md', (root / 'data/sources.md').read_text(encoding='utf-8'))
    write(output/'sources.json',as_json(catalog['sources']))
    if origin:
        write(output/'sitemap.xml','<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join(f'<url><loc>{esc(origin+"/"+path)}</loc></url>' for path in routes)+'</urlset>\n')
        write(output/'robots.txt',f'User-agent: *\nAllow: /\nSitemap: {origin}/sitemap.xml\n')
    else:
        write(output/'sitemap.xml','<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></urlset>\n')
        write(output/'robots.txt','User-agent: *\nDisallow: /\n')
    headers = '/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n  X-Frame-Options: DENY\n  Permissions-Policy: camera=(), microphone=(), geolocation=()\n'
    if not origin:
        headers += '  X-Robots-Tag: noindex\n'
    for route in ('/catalog.json', '/llms.txt', '/data/*', '/problems/*', '/protocols/*', '/experiments/*'):
        headers += f'\n{route}\n  Cache-Control: public, max-age=0, must-revalidate\n'
    write(output / '_headers', headers)
    notfound='<article class="article-content"><h1>这个页面不存在</h1><p>链接可能已变更。请返回问题库继续查找。</p><a href="/">返回首页</a></article>'
    write(output/'404.html',render(shell,'页面未找到 · Open PrintLab','页面不存在',notfound,'404.html','/',catalog,None))
    packaged=package_skills(root,output/'downloads')
    manifest={'version':meta['version'],'knowledge_hash':meta['generated_from'],'counts':meta['counts'],'routes':routes,'site_url':origin,'indexable':bool(origin),'skills':[p.name for p in packaged]}
    write(output/'build-manifest.json',as_json(manifest))
    return manifest
