"""Render static pages from public catalog data and Markdown."""
from __future__ import annotations

import html
import json
import posixpath
from urllib.parse import urlsplit, urlunsplit

from knowledge import MARKDOWN


LABELS = {"adhesion": "首层与附着", "extrusion": "挤出与流量", "surface": "表面质量", "geometry": "尺寸与配合", "support": "支撑", "motion": "运动与层移"}


def esc(value):
    return html.escape(str(value), quote=True)


def list_html(items):
    return "<ul>" + "".join(f"<li>{esc(item)}</li>" for item in items) + "</ul>"


def source_section(ids, sources):
    mapping = {s["id"]: s for s in sources}
    return '<section id="sources"><h2>来源与依据</h2><ul class="source-list">' + "".join(
        f'<li><a href="{esc(mapping[i]["url"])}" rel="noopener noreferrer">{esc(mapping[i]["title"])}</a><small><code>{esc(i)}</code> · {esc(mapping[i]["publisher"])} · 访问于 {esc(mapping[i]["accessed_at"])}</small></li>'
        for i in dict.fromkeys(ids)) + '</ul><p class="muted">本文是基于来源整理的参考指导；不代表本项目已经实测。原资料保留其许可。</p></section>'


def problem_card(p):
    tags = " ".join(p["scope"]["materials"])
    return f'''<article class="problem-card" data-category="{esc(p['category'])}">
<div class="card-meta"><span>{esc(LABELS.get(p['category'], p['category']))}</span><span class="badge">参考指导</span></div>
<h3><a href="problems/{esc(p['id'])}/">{esc(p['title'])}</a></h3><p>{esc(p['summary'])}</p>
<div class="card-bottom"><span>{esc(tags)}</span><span>{len(p['source_ids'])} 条来源</span></div></article>'''


def protocol_card(p):
    return f'''<article class="protocol-card"><div><span class="badge">待实测协议</span><h3><a href="protocols/{esc(p['id'])}/">{esc(p['title'])}</a></h3><p>{esc(p['summary'])}</p></div><span>{len(p['measurements'])} 项观察指标</span></article>'''


def detail_problem(p, catalog, intro, body, markdown_url):
    source_ids = p["source_ids"] + [i for h in p["hypotheses"] for i in h["source_ids"]]
    hypotheses = "".join(f'<section class="hypothesis"><h3>{esc(h["explanation"])}</h3>{list_html(h["checks"])}</section>' for h in p["hypotheses"])
    related = [q for q in catalog["protocols"] if p["id"] in q["applicable_problem_ids"]]
    related_html = list_html([]) if not related else '<ul>' + ''.join(f'<li><a href="../../protocols/{esc(q["id"])}/">{esc(q["title"])}</a></li>' for q in related) + '</ul>'
    if body is None:
        body = f'<section><h2>如何识别</h2>{list_html(p["symptoms"])}</section><section><h2>先确认这些条件</h2>{list_html(p["diagnostic_questions"])}</section><section><h2>先做的检查</h2>{list_html(p["first_checks"])}</section><section><h2>候选原因与排查</h2>{hypotheses}</section><section><h2>需要打印时怎样测试</h2>{list_html(p["experiment_ideas"])}</section>'
    return f'''<article class="article-content"><nav class="breadcrumb"><a href="../../">首页</a><span>/</span><a href="../../#library">问题库</a></nav>
<header class="article-header"><p class="eyebrow">{esc(LABELS.get(p['category'], p['category']))} · 参考指导</p>{intro}<p class="article-meta">修订日期 {esc(p['updated_at'])} · {esc(p['content_license'])} · <a href="{esc(markdown_url)}">Markdown</a></p></header>
<aside class="evidence-note"><strong>适用条件</strong><p>工艺：FFF；材料：{esc('、'.join('通用参考' if v == 'any' else v for v in p['scope']['materials']))}；设备：{esc('、'.join('通用参考' if v == 'any' else v for v in p['scope']['printers']))}。具体参数应结合自己的设备、材料与真实实验确定。</p><p>证据状态：参考资料；本项目关联实测记录 {len(p['evidence']['experiment_ids'])} 条。</p></aside>
{body}<section><h2>相关实验协议</h2>{related_html if related else '<p>暂无直接关联协议，欢迎补充可比较的实验设计。</p>'}</section>
{source_section(source_ids,catalog['sources'])}<footer class="article-actions"><a class="button button-primary" href="../../#contribute">贡献测试结果</a><a class="button button-secondary" href="../../#agents">让自己的 AI 使用这些资料</a></footer></article>'''


def detail_protocol(p, catalog, intro, body, markdown_url):
    measurements = ''.join(f'<tr><td>{esc(m["label"])}</td><td>{esc(m["unit"])}</td><td>{esc(m["method"])}</td></tr>' for m in p['measurements'])
    related = ''.join(f'<li><a href="../../problems/{esc(i)}/">{esc(next(q["title"] for q in catalog["problems"] if q["id"]==i))}</a></li>' for i in p['applicable_problem_ids'])
    if body is None:
        body = f'<section><h2>操作步骤</h2><ol>{"".join(f"<li>{esc(s)}</li>" for s in p["steps"])}</ol></section><section><h2>保持一致的条件</h2>{list_html(p["controlled_conditions"])}</section><section><h2>同盘测试的成立条件</h2>{list_html(p["same_plate"]["allowed_conditions"])}</section><section><h2>需要分开打印的情况</h2>{list_html(p["same_plate"]["separate_run_conditions"])}</section><section><h2>比较时的注意事项</h2>{list_html(p["same_plate"]["cautions"])}</section><section><h2>如何记录结果</h2><div class="table-scroll"><table><thead><tr><th>指标</th><th>单位</th><th>方法</th></tr></thead><tbody>{measurements}</tbody></table></div></section>'
    return f'''<article class="article-content"><nav class="breadcrumb"><a href="../../">首页</a><span>/</span><a href="../../#protocols">实验协议</a></nav><header class="article-header"><p class="eyebrow">实验协议 · 尚未执行</p>{intro}<p class="article-meta">{esc(p['content_license'])} · <a href="{esc(markdown_url)}">Markdown</a></p></header><aside class="evidence-note"><strong>这是一份实验设计</strong><p>需要核对切片器版本和按对象设置能力，再选择同盘或分盘执行。计划不代表已经打印成功。</p></aside>
{body}<section><h2>关联问题</h2><ul>{related}</ul></section>{source_section(p['source_ids'],catalog['sources'])}</article>'''


def markdown_html(tokens, source_path, output_dir, routes):
    for token in tokens:
        for child in token.children or []:
            if child.type != "link_open":
                continue
            link = urlsplit(child.attrGet("href"))
            if link.scheme or link.netloc or not link.path or link.path.startswith("/"):
                continue
            target = posixpath.normpath(posixpath.join(posixpath.dirname(source_path), link.path))
            if target in routes:
                destination = routes[target]
                relative = posixpath.relpath(destination, output_dir)
                if destination.endswith("/"):
                    relative += "/"
                child.attrSet("href", urlunsplit(("", "", relative, link.query, link.fragment)))
    return MARKDOWN.renderer.render(tokens, MARKDOWN.options, {})


def render(template, title, description, content, path, base, catalog, origin, structured=None):
    canonical = f'{origin}/{path}' if origin else None
    extra = '<meta name="robots" content="index,follow,max-image-preview:large">' if origin else '<meta name="robots" content="noindex,follow">'
    extra += f'<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}"><meta property="og:type" content="website"><meta property="og:locale" content="zh_CN">'
    if canonical:
        extra += f'<meta property="og:url" content="{esc(canonical)}">'
    if structured:
        extra += '<script type="application/ld+json">'+json.dumps(structured,ensure_ascii=False).replace('<','\\u003c')+'</script>'
    substitutions={
        '{{TITLE}}':esc(title), '{{DESCRIPTION}}':esc(description), '{{BASE_PATH}}':base,
        '{{CANONICAL}}':f'<link rel="canonical" href="{esc(canonical)}">' if canonical else '',
        '{{META_EXTRA}}':extra, '<!-- STATIC_CONTENT -->':content,
        '{{PROBLEM_COUNT}}':str(len(catalog['problems'])), '{{PROTOCOL_COUNT}}':str(len(catalog['protocols'])), '{{EXPERIMENT_COUNT}}':str(len(catalog['experiments'])),
        '{{REPOSITORY_URL}}':esc(catalog['meta']['repository_url'] or ''),
    }
    for token,value in substitutions.items():template=template.replace(token,value)
    return template
