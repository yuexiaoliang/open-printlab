#!/usr/bin/env python3
"""One local command surface shared by all agents. No model or printer service."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def local_experiments(root, args):
    from validate import read_local_history

    records, findings = read_local_history(root, workspace_root=args.workspace)
    result = {"ok": not findings, "scope": "private-experiments"}
    if findings:
        result["findings"] = findings
    elif args.command == "validate":
        result["checked_records"] = len(records)
    else:
        corrections = {}
        for record, _ in records.values():
            if record["correction_of"]:
                corrections.setdefault(record["correction_of"], []).append(record["id"])

        matches = []
        for record_id in sorted(records):
            record, path = records[record_id]
            printer = record["context"]["printer"]
            model = printer["model"]["value"]
            unit = printer["unit_id"]["value"]
            spool = record["context"]["material"]["spool_id"]["value"]
            if args.problem is not None and args.problem not in record["problem_ids"]:
                continue
            if args.printer is not None and (model is None or model.casefold() != args.printer.casefold()):
                continue
            if args.unit is not None and unit != args.unit:
                continue
            if args.spool is not None and spool != args.spool:
                continue
            if args.status is not None and record["status"] != args.status:
                continue
            matches.append({
                "id": record_id, "title": record["title"], "path": path,
                "status": record["status"], "run_id": record["run"]["id"],
                "recorded_at": record["provenance"]["recorded_at"], "problem_ids": record["problem_ids"],
                "printer": model, "unit_id": unit, "spool_id": spool,
                "correction_of": record["correction_of"], "local_corrections": sorted(corrections.get(record_id, [])),
                "observations": [
                    {key: observation[key] for key in ("specimen_id", "outcome", "summary")}
                    for observation in record["observations"]
                ],
            })
        result["records"] = matches
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if findings else 0


def main():
    parser=argparse.ArgumentParser(description='Open PrintLab repository tools')
    parser.add_argument('--root',type=Path,default=ROOT)
    commands=parser.add_subparsers(dest='command',required=True)
    validate = commands.add_parser('validate')
    validate.add_argument('--local', action='store_true', help='连同公开引用检查 .local/experiments 中的私人记录')
    history = commands.add_parser('history', help='检索通过校验的私人实验记录')
    history.add_argument('--problem', help='问题编号')
    history.add_argument('--printer', help='打印机型号，完整匹配，忽略大小写')
    history.add_argument('--unit', help='本地设备代号')
    history.add_argument('--spool', help='料卷代号')
    history.add_argument('--status', choices=('planned', 'completed', 'aborted'), help='记录状态')
    commands.add_parser('check')
    build=commands.add_parser('build');build.add_argument('--site-url');build.add_argument('--output',type=Path)
    package=commands.add_parser('package');package.add_argument('--output',type=Path)
    new=commands.add_parser('new-experiment');new.add_argument('--id',required=True);new.add_argument('--title',required=True);new.add_argument('--protocol',default='support-gap-interface');new.add_argument('--output',type=Path)
    for command in (new, history, validate):
        command.add_argument('--workspace', type=Path, metavar='DIR',
                             help='保存私人记录和附件的打印项目目录，使用其 .local/（默认使用资料根目录）')
    args=parser.parse_args();root=args.root.resolve()
    if getattr(args, 'workspace', None) is not None:
        if args.command == 'validate' and not args.local:
            parser.error('校验私人项目请使用 validate --local --workspace DIR')
        args.workspace = args.workspace.resolve()
        if not args.workspace.is_dir():
            parser.error('--workspace 需要已存在的打印项目目录')
    if args.command == 'history' or (args.command == 'validate' and args.local):
        return local_experiments(root, args)
    from validate import validate_repository
    if args.command in ('validate','check','build','package'):
        findings=validate_repository(root)
        if findings:
            print(json.dumps({'ok':False,'findings':findings},ensure_ascii=False,indent=2));return 1
        print(json.dumps({'ok':True,'check':'data-conformance','note':'格式合规不认证实测真实性'},ensure_ascii=False))
    if args.command=='check':
        result=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=root)
        if result.returncode:return result.returncode
        for path in (root/'website').glob('*.js'):
            try:
                result=subprocess.run(['node','--check',str(path)],cwd=root)
                if result.returncode:return result.returncode
            except FileNotFoundError:
                print('Node unavailable: JavaScript syntax check not executed',file=sys.stderr);return 2
        policy = json.loads((root / 'governance/policy.json').read_text(encoding='utf-8'))
        feature_tests = policy.get('feature_test_directory')
        if feature_tests and any((root / feature_tests).glob('test_*.py')):
            result = subprocess.run(
                [sys.executable, '-m', 'unittest', 'discover', '-s', feature_tests, '-p', 'test_*.py', '-v'],
                cwd=root,
            )
            if result.returncode:
                return result.returncode
        print('All executable repository checks passed. Agent behavioral evals require separate execution and review.')
    elif args.command=='build':
        from build import build_site
        print(json.dumps(build_site(root,args.output,args.site_url),ensure_ascii=False,indent=2))
    elif args.command=='package':
        from build import package_skills
        print(json.dumps({'packages':[str(p) for p in package_skills(root,args.output or root/'releases')]},ensure_ascii=False))
    elif args.command=='new-experiment':
        if not re.fullmatch(r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*',args.id):parser.error('id must be stable lowercase kebab-case')
        from validate import read_protocol_for_draft
        protocol, revision = read_protocol_for_draft(root, args.protocol)
        record=json.loads((root/'templates/experiment.json').read_text(encoding='utf-8'))
        record['id']=args.id;record['run']['id']=args.id+'-run';record['title']=args.title
        record['protocol_id']=protocol['id'];record['problem_ids']=protocol['applicable_problem_ids'];record['purpose']=protocol['summary']
        record['provenance']['recorded_at']=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
        project=json.loads((root/'project.json').read_text(encoding='utf-8'))
        revisions = {
            'knowledge_revision': project['knowledge_version'],
            'policy_revision': project['policy_version'],
            'tool_revision': project['version'],
            'protocol_revision': revision,
        }
        for key, value in revisions.items():
            record['versions'][key] = {'value': value, 'unknown_reason': None}
        workspace = (args.workspace or root) / '.local'
        private_directory = workspace / 'experiments'
        if args.output is None and (workspace.is_symlink() or private_directory.is_symlink()):
            parser.error('私人实验目录不能是符号链接')
        output=args.output or private_directory/f'{args.id}.json'
        output.parent.mkdir(parents=True,exist_ok=True)
        if args.workspace is not None and args.output is None:
            try:
                with (workspace / '.gitignore').open('x', encoding='utf-8') as ignore:
                    ignore.write('*\n')
            except FileExistsError:
                pass  # Keep the project's existing ignore rules.
        with output.open('x',encoding='utf-8') as f:json.dump(record,f,ensure_ascii=False,indent=2);f.write('\n')
        print(json.dumps({'created':str(output),'status':'planned','public':False,'note':'未执行；补齐条件后再打印'},ensure_ascii=False))
    return 0


if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,OSError) as exc:
        print(json.dumps({'ok':False,'error':str(exc)},ensure_ascii=False),file=sys.stderr);sys.exit(1)
