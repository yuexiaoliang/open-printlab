"""Read candidate files as data; never import or execute code from a PR."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import subprocess

IGNORED={'.git','.local','.venv','dist','releases','node_modules','__pycache__','.openai'}


def file_map(root):
    result={}
    root = Path(root)
    if (root / '.git').exists():
        # A tracked file is part of the PR even when it matches an ignore pattern.
        listing = subprocess.run(
            ['git', '-C', str(root), 'ls-files', '-t', '--stage', '--others', '--exclude-standard', '-z'],
            capture_output=True, check=True,
        )
        paths = []
        for entry in listing.stdout.decode('utf-8', 'surrogateescape').split('\0'):
            if not entry:
                continue
            if entry.startswith('? '):
                paths.append(root / entry[2:])
                continue
            metadata, name = entry.split('\t', 1)
            _, mode, object_id, _ = metadata.split()
            if mode == '160000':
                result[name] = 'GITLINK:' + object_id
            else:
                paths.append(root / name)
    else:
        paths = (p for p in root.rglob('*') if not IGNORED.intersection(p.relative_to(root).parts))
    for p in paths:
        rel=p.relative_to(root)
        if p.is_symlink():
            result[rel.as_posix()] = 'SYMLINK:' + str(p.readlink())
        elif p.is_file():
            mode = 'EXECUTABLE:' if p.stat().st_mode & 0o100 else ''
            result[rel.as_posix()] = mode + hashlib.sha256(p.read_bytes()).hexdigest()
    return result


def development_file(path, policy):
    filename = Path(path)
    if path in policy.get('development_files', ()):
        return True
    return any(
        path.startswith(prefix) and filename.suffix.lower() in extensions
        for prefix, extensions in policy.get('development_extensions', {}).items()
    )


def release_metadata_only(base_file, candidate_file, fields):
    if not fields:
        return False
    try:
        old, new = (json.loads(path.read_text(encoding='utf-8')) for path in (base_file, candidate_file))
    except (UnicodeError, ValueError):
        return False
    if not isinstance(old, dict) or not isinstance(new, dict) or old.keys() != new.keys():
        return False
    for field in fields:
        if field in old:
            if not isinstance(new[field], str):
                return False
            del old[field], new[field]
    return json.dumps(old, sort_keys=True) == json.dumps(new, sort_keys=True)


def assess_changes(base, candidate):
    base=Path(base);candidate=Path(candidate)
    policy=json.loads((base/'governance/policy.json').read_text(encoding='utf-8'))
    before,after=file_map(base),file_map(candidate)
    changes=[];reasons=[]
    for path in sorted(set(before)|set(after)):
        if before.get(path)==after.get(path):continue
        kind='added' if path not in before else 'deleted' if path not in after else 'modified'
        changes.append({'path':path,'kind':kind})
        old, new = before.get(path, ''), after.get(path, '')
        if any(value.startswith(('SYMLINK:', 'GITLINK:')) for value in (old, new)):
            reasons.append({'path':path,'rule':'PATH-001','reason':'symlink or submodule requires explicit review'})
            continue
        if old.startswith('EXECUTABLE:') != new.startswith('EXECUTABLE:'):
            reasons.append({'path':path,'rule':'PATH-001','reason':'executable permission changed'})
            continue
        if path.startswith(tuple(policy['immutable_prefixes'])) and kind != 'added':
            reasons.append({'path':path,'rule':'EVID-002','reason':'existing raw record or evidence changed'})
            continue
        filename = Path(path)
        if (path.lower() in policy.get('protected_files', ())
                or path.lower().startswith(tuple(policy.get('protected_prefixes', ())))
                or filename.name.lower() in ('agents.md', 'agents.override.md', 'claude.md', 'skill.md')
                or IGNORED.intersection(filename.parts)
                or any(part.startswith(('.', '_')) for part in filename.parts)):
            reasons.append({'path':path,'rule':'GOV-001','reason':'reserved file or configuration'})
            continue
        if development_file(path, policy):
            continue
        if (kind == 'added' and filename.parent.as_posix() == policy.get('feature_test_directory')
                and filename.match('test_*.py') and filename.stem.isidentifier()):
            continue
        if (path == 'project.json' and kind == 'modified'
                and release_metadata_only(base/path, candidate/path, policy.get('release_metadata_fields', ()))):
            continue
        ordinary=path in policy['ordinary_files'] or any(path.startswith(prefix) for prefix in policy['ordinary_prefixes'])
        if path.startswith(('data/problems/', 'data/protocols/')) and Path(path).suffix not in ('.md', '.json'):
            ordinary=False
        if path.startswith('data/experiments/') and Path(path).suffix != '.json':
            ordinary=False
        if path.startswith('data/evidence/') and Path(path).suffix.lower() not in ('.png','.jpg','.jpeg','.webp','.3mf','.stl','.json','.csv','.txt','.pdf'):
            ordinary=False
        if not ordinary:reasons.append({'path':path,'rule':'GOV-001','reason':'outside ordinary contribution scope'})
        elif kind=='deleted':reasons.append({'path':path,'rule':'DATA-001','reason':'removal requires review of downstream effects'})
        elif path=='data/sources.md' and kind=='modified':
            old_lines=(base/path).read_text(encoding='utf-8').splitlines()
            new_lines=(candidate/path).read_text(encoding='utf-8').splitlines()
            if new_lines[:len(old_lines)] != old_lines:
                reasons.append({'path':path,'rule':'EVID-002','reason':'existing source registry lines changed or removed'})
        elif (kind=='modified' and path!='data/sources.json'
              and not path.startswith(tuple(policy.get('editable_guidance_prefixes', ())))):
            reasons.append({'path':path,'rule':'EVID-001','reason':'existing guidance or protocol changes need content review'})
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
