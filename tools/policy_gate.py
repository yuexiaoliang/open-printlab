"""Trusted-branch GitHub gate. Does not execute candidate code or accept PR rules."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.request import Request, urlopen

from change_guard import assess_changes
from validate import validate_repository


def api(path,method='GET',payload=None):
    token=os.environ['GITHUB_TOKEN']
    request=Request('https://api.github.com/'+path,method=method,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','Content-Type':'application/json'},data=json.dumps(payload).encode() if payload is not None else None)
    with urlopen(request,timeout=30) as response:return json.load(response)


def approve_for_head(comments,head,maintainers,prefix):
    expected=prefix+' '+head
    return any(c.get('user',{}).get('login') in maintainers and c.get('user',{}).get('type')=='User' and c.get('body','').strip()==expected for c in comments)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--base',required=True,type=Path);parser.add_argument('--candidate',required=True,type=Path);parser.add_argument('--pr',required=True,type=int)
    args=parser.parse_args();repo=os.environ['GITHUB_REPOSITORY']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):raise ValueError('invalid repository')
    expected=os.environ['EXPECTED_HEAD']
    if not re.fullmatch(r'[0-9a-f]{40}',expected):raise ValueError('invalid commit SHA')
    def status(state,description):
        return api(f'repos/{repo}/statuses/{expected}',method='POST',payload={'state':state,'context':'policy/gate','description':description,'target_url':f'https://github.com/{repo}/actions/runs/{os.environ["GITHUB_RUN_ID"]}'})
    status('pending','Validating current commit using trusted baseline policy')
    try:
        pr=api(f'repos/{repo}/pulls/{args.pr}');head=pr['head']['sha']
        actual=subprocess.run(['git','-C',str(args.candidate),'rev-parse','HEAD'],check=True,capture_output=True,text=True).stdout.strip()
        if head!=expected or actual!=expected:raise ValueError('PR or checkout changed; rerun on current HEAD')
        policy=json.loads((args.base/'governance/policy.json').read_text(encoding='utf-8'))
        report=assess_changes(args.base,args.candidate)
        # Validators and schemas both come from the trusted base. Candidate JSON is input only.
        findings=validate_repository(args.candidate,schema_root=args.base/'schemas')
        comments=[]
        if report['requires_review']:
            page=1
            while True:
                batch=api(f'repos/{repo}/issues/{args.pr}/comments?per_page=100&page={page}');comments.extend(batch)
                if len(batch)<100:break
                page+=1
        approved=approve_for_head(comments,head,policy['maintainers'],policy['approval_prefix'])
        ok=not findings and (not report['requires_review'] or approved)
        if api(f'repos/{repo}/pulls/{args.pr}')['head']['sha']!=expected:raise ValueError('PR advanced during check')
        print(json.dumps({'ok':ok,'head':head,'report':report,'findings':findings,'approved_for_head':approved},ensure_ascii=False,indent=2))
        status('success' if ok else 'failure','Baseline policy and data checks passed' if ok else 'Fix data violations or obtain current-commit maintainer review')
    except Exception:
        status('failure','Policy execution failed; review logs and rerun')
        raise
    return 0 if ok else 1


if __name__=='__main__':sys.exit(main())
