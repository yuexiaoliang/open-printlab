"""Read candidate files as data; never import or execute code from a PR."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

IGNORED={'.git','.local','.venv','dist','releases','node_modules','__pycache__','.openai'}


def file_map(root):
    result={}
    for p in sorted(Path(root).rglob('*')):
        rel=p.relative_to(root)
        if any(part in IGNORED for part in rel.parts):continue
        if p.is_symlink():result[rel.as_posix()]='SYMLINK:'+str(p.readlink());continue
        if p.is_file():result[rel.as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    return result


def assess_changes(base, candidate):
    base=Path(base);candidate=Path(candidate)
    policy=json.loads((base/'governance/policy.json').read_text(encoding='utf-8'))
    before,after=file_map(base),file_map(candidate)
    changes=[];reasons=[]
    for path in sorted(set(before)|set(after)):
        if before.get(path)==after.get(path):continue
        kind='added' if path not in before else 'deleted' if path not in after else 'modified'
        changes.append({'path':path,'kind':kind})
        if any(snapshot.get(path, '').startswith('SYMLINK:') for snapshot in (before, after)):
            reasons.append({'path':path,'rule':'PATH-001','reason':'symlink requires explicit review'})
            continue
        immutable=any(path.startswith(prefix) for prefix in policy['immutable_prefixes'])
        ordinary=path in policy['ordinary_files'] or any(path.startswith(prefix) for prefix in policy['ordinary_prefixes'])
        if path.startswith(('data/problems/', 'data/protocols/')) and Path(path).suffix not in ('.md', '.json'):
            ordinary=False
        if path.startswith('data/experiments/') and Path(path).suffix != '.json':
            ordinary=False
        if path.startswith('data/evidence/') and Path(path).suffix.lower() not in ('.png','.jpg','.jpeg','.webp','.3mf','.stl','.json','.csv','.txt','.pdf'):
            ordinary=False
        if immutable and kind!='added':reasons.append({'path':path,'rule':'EVID-002','reason':'existing raw record or evidence changed'})
        elif not ordinary:reasons.append({'path':path,'rule':'GOV-001','reason':'outside ordinary data contribution scope'})
        elif kind=='deleted':reasons.append({'path':path,'rule':'DATA-001','reason':'removal requires review of downstream effects'})
        elif path=='data/sources.md' and kind=='modified':
            old_lines=(base/path).read_text(encoding='utf-8').splitlines()
            new_lines=(candidate/path).read_text(encoding='utf-8').splitlines()
            if new_lines[:len(old_lines)] != old_lines:
                reasons.append({'path':path,'rule':'EVID-002','reason':'existing source registry lines changed or removed'})
        elif kind=='modified' and path!='data/sources.json':reasons.append({'path':path,'rule':'EVID-001','reason':'existing guidance or protocol changes need content review'})
        elif path=='data/sources.json' and kind=='modified':
            try:
                old_sources=json.loads((base/path).read_text(encoding='utf-8'))
                new_sources=json.loads((candidate/path).read_text(encoding='utf-8'))
                newer={item['id']:item for item in new_sources}
                if any(newer.get(item['id'])!=item for item in old_sources):
                    reasons.append({'path':path,'rule':'EVID-002','reason':'existing source metadata changed or removed'})
            except (ValueError,TypeError,KeyError):
                reasons.append({'path':path,'rule':'DATA-001','reason':'source append-only check could not be completed'})
    return {'policy_version':policy['version'],'changes':changes,'requires_review':bool(reasons),'reasons':reasons}
