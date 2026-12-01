"""Read the Markdown that contributors write into the existing public record formats."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import re
import tomllib

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode
from ruamel.yaml import YAML, YAMLError


MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable("table")
PROBLEM_LISTS = {
    "如何识别": "symptoms",
    "先问什么": "diagnostic_questions",
    "先做哪些检查": "first_checks",
}
PROTOCOL_LISTS = {"操作步骤": "steps", "固定条件": "controlled_conditions"}
PLATE_LISTS = {"可以同盘": "allowed_conditions", "需要分盘": "separate_run_conditions", "比较时注意": "cautions"}
MEASUREMENT_COLUMNS = ("指标", "记录键", "单位", "记录方法")
SOURCE_COLUMNS = ("编号", "标题", "网址", "发布方", "访问日期", "权利说明")


@dataclass
class Article:
    record: dict
    source: str
    blocks: list[SyntaxTreeNode]


def inline_text(node: SyntaxTreeNode) -> str:
    """Plain text for search and JSON, preserving inline code and soft breaks."""
    if node.type in ("softbreak", "hardbreak"):
        return "\n"
    if node.children:
        return "".join(inline_text(child) for child in node.children)
    return node.content


def sections(blocks, tag):
    result = {}
    current = None
    for block in blocks:
        if block.tag == tag and block.type == "heading":
            title = inline_text(block)
            if title in result:
                raise ValueError(f"标题重复：{title}")
            current = result[title] = []
        elif current is not None:
            current.append(block)
    return result


def list_items(blocks):
    return [
        "\n".join(inline_text(part) for part in item.children)
        for block in blocks if block.type in ("bullet_list", "ordered_list")
        for item in block.children
    ]


def required_section(groups, name):
    if name not in groups:
        raise ValueError(f"缺少 Markdown 标题：## {name}")
    return groups[name]


def table_rows(blocks, columns, lines):
    tables = [block for block in blocks if block.type == "table"]
    if len(tables) != 1:
        raise ValueError(f"请填写一张表格，表头为 {' | '.join(columns)}")
    header, *bodies = tables[0].children
    if tuple(inline_text(cell) for cell in header.children[0].children) != columns:
        raise ValueError(f"表头应为 {' | '.join(columns)}")
    for body in bodies:
        for row in body.children:
            # CommonMark tables silently pad or truncate ragged rows. In a
            # record this would drop data or move a value into the wrong field.
            line = lines[row.map[0]].strip()
            cells = re.split(r"(?<!\\)\|", line)
            if line.startswith("|"):
                cells = cells[1:]
            if cells and cells[-1] == "":
                cells.pop()
            if len(cells) != len(columns):
                raise ValueError(f"表格第 {row.map[0] + 1} 行应有 {len(columns)} 列")
            yield [inline_text(cell) for cell in row.children]


def parse_sources(text):
    tree = SyntaxTreeNode(MARKDOWN.parse(text))
    if not tree.children or tree.children[-1].type != "table":
        raise ValueError("来源登记的最后一段必须是完整表格，请紧接上一行追加来源")
    keys = ("id", "title", "url", "publisher", "accessed_at", "license_note")
    return [dict(zip(keys, row, strict=True)) for row in table_rows(tree.children, SOURCE_COLUMNS, text.splitlines())]


def hypotheses(blocks):
    result = []
    for explanation, content in sections(blocks, "h3").items():
        marker = content[0].children[0].content if content and content[0].type == "paragraph" else ""
        match = re.fullmatch(r"编号 `([^`]+)`\s*·\s*依据 (`[^`]+`(?:、`[^`]+`)*)", marker)
        if not match:
            raise ValueError(f"候选原因需注明编号和依据：{explanation}")
        result.append({"id": match[1], "explanation": explanation, "checks": list_items(content[1:]),
                       "source_ids": re.findall(r"`([^`]+)`", match[2])})
    return result


def split_front_matter(text: str) -> tuple[dict, list[str]]:
    lines = text.splitlines(keepends=True)
    legacy = bool(lines and lines[0].strip() == "+++")
    marker = "+++" if legacy else "---"
    # An indented --- inside a YAML block scalar is part of its text.
    trim = str.strip if legacy else str.rstrip
    if not lines or trim(lines[0]) != marker:
        raise ValueError("文章开头需要用 --- 包围的 YAML 文档头")
    for end, line in enumerate(lines[1:], 1):
        if trim(line) == marker:
            break
    else:
        raise ValueError(f"文章属性缺少结束的 {marker}")
    header = "".join(lines[1:end])
    if legacy:
        attributes = tomllib.loads(header)
    else:
        parser = YAML(typ="safe", pure=True)
        try:
            attributes = parser.load(header)
        except YAMLError as exc:
            raise ValueError(f"YAML 文档头格式有误：{exc}") from exc
        if not isinstance(attributes, dict) or not all(isinstance(key, str) for key in attributes):
            raise ValueError("YAML 文档头需要使用文字字段名的键值表")
    return attributes, lines[end + 1:]


def parse_article(text: str, kind: str, record_id: str) -> Article:
    meta, body_lines = split_front_matter(text)
    blocks = SyntaxTreeNode(MARKDOWN.parse("".join(body_lines))).children
    if len(blocks) < 2 or blocks[0].tag != "h1" or blocks[1].type != "paragraph":
        raise ValueError("正文以一个一级标题和一段摘要开头")
    if any(block.tag == "h1" for block in blocks[1:]):
        raise ValueError("一篇文章只能有一个一级标题")

    groups = sections(blocks[2:], "h2")
    record = {"schema_version": "1.0.0", "kind": kind, "id": record_id, "title": inline_text(blocks[0]),
              "summary": inline_text(blocks[1]), "content_license": "CC-BY-4.0"}
    try:
        record["source_ids"] = meta.pop("sources")
        if kind == "problem":
            record["category"] = meta.pop("category")
            record["aliases"] = meta.pop("aliases", [])
            record["scope"] = {"process": "FFF", "materials": meta.pop("materials"), "printers": meta.pop("printers")}
            record["evidence"] = {"level": meta.pop("evidence"), "experiment_ids": meta.pop("experiments", [])}
            updated = meta.pop("updated_at")
            record["updated_at"] = updated.isoformat() if type(updated) is date else updated
            for heading, key in PROBLEM_LISTS.items():
                record[key] = list_items(required_section(groups, heading))
            record["hypotheses"] = hypotheses(required_section(groups, "可能原因"))
            record["experiment_ideas"] = list_items(groups.get("需要试打时", []))
        elif kind == "protocol":
            record["status"] = meta.pop("status")
            record["applicable_problem_ids"] = meta.pop("problems")
            for heading, key in PROTOCOL_LISTS.items():
                record[key] = list_items(required_section(groups, heading))
            record["same_plate"] = {key: list_items(required_section(groups, name)) for name, key in PLATE_LISTS.items()}
            measures = table_rows(required_section(groups, "如何记录结果"), MEASUREMENT_COLUMNS, body_lines)
            record["measurements"] = [dict(zip(("label", "key", "unit", "method"), row, strict=True)) for row in measures]
        else:
            raise ValueError(f"不支持的文章类型：{kind}")
    except KeyError as exc:
        raise ValueError(f"文章缺少属性：{exc.args[0]}") from exc
    if meta:
        raise ValueError(f"未知文章属性：{', '.join(meta)}")
    return Article(record, text, blocks)
