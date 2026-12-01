"""Functional coverage: adding data must add every public discovery surface."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build import build_site, package_skills, safe_site_url
from validate import read_public_library, validate_repository


class DataDrivenBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)/'repository'
        shutil.copytree(ROOT,self.root,ignore=shutil.ignore_patterns('.git','.local','dist','releases','__pycache__','.venv','.openai'))
    def tearDown(self):self.temp.cleanup()

    def test_added_data_appears_in_pages_index_markdown_sitemap_and_skill(self):
        p, _ = next(iter(read_public_library(self.root).records['problem'].values()))
        p['id']='new-data-without-code-changes';p['title']='新增数据验证';p['evidence']['experiment_ids']=[]
        (self.root/'data/problems'/f'{p["id"]}.json').write_text(json.dumps(p,ensure_ascii=False))
        manifest=build_site(self.root,site_url='https://printlab.example')
        out=self.root/'dist';route=f'problems/{p["id"]}/'
        self.assertTrue((out/route/'index.html').exists())
        self.assertIn(p['title'],(out/'index.html').read_text())
        self.assertIn(p['title'],(out/'catalog.json').read_text())
        self.assertIn(route,(out/'sitemap.xml').read_text())
        self.assertIn(route,(out/'llms.txt').read_text())
        self.assertIn(p['title'],(out/route/'index.md').read_text())
        self.assertIn(route,manifest['routes'])
        with zipfile.ZipFile(out/'downloads/print-diagnose.zip') as z:
            self.assertTrue(any(name.endswith(f'data/problems/{p["id"]}.json') for name in z.namelist()))

    def test_rebuild_removes_stale_generated_files(self):
        build_site(self.root);obsolete=self.root/'dist/obsolete.html';obsolete.write_text('old')
        build_site(self.root);self.assertFalse(obsolete.exists())

    def test_markdown_contribution_reaches_readers_and_both_skills(self):
        def add_article(kind, name, replacements):
            path = self.root / 'data' / (kind + 's') / (name + '.md')
            text = (self.root / 'templates' / (kind + '.md')).read_text()
            for old, new in replacements.items():
                text = text.replace(old, new)
            path.write_text(text, encoding='utf-8')
            return path

        guide = add_article('problem', 'guide-test', {
            'YYYY-MM-DD': '2026-12-01', 'source-id': 'prusa-stringing',
            '用用户会说的话描述打印问题': '临时排查指南', 'category: surface': 'aliases: [检索样例]\ncategory: surface',
            '用一段话写出从哪个现象开始排查，以及适用的条件。': '从**切片预览**开始排查。',
        })
        protocol = add_article('protocol', 'protocol-test', {'problem-id': 'guide-test', 'source-id': 'prusa-stringing'})
        with (self.root / 'CONTRIBUTING.md').open('a', encoding='utf-8') as guide_doc:
            guide_doc.write('\n[临时示例模板](templates/problem.md)\n')
        extra = '\n## 补充判断\n\n观察**细节**后再看[测试方案](../protocols/protocol-test.md)。\n\n<i>原样展示</i>\n'
        guide.write_text(guide.read_text() + extra)
        manifest = build_site(self.root, site_url='https://printlab.example')
        site = self.root / 'dist'
        page = site / 'problems/guide-test'
        rendered = (page / 'index.html').read_text()
        self.assertIn('<p class="article-lead">从<strong>切片预览</strong>开始排查。</p>', rendered)
        self.assertIn('<strong>细节</strong>', rendered)
        self.assertIn('&lt;i&gt;原样展示&lt;/i&gt;', rendered)
        self.assertIn('href="../../protocols/protocol-test/"', rendered)
        self.assertIn('https://help.prusa3d.com/', rendered)
        self.assertIn(extra.strip(), (site / 'data/problems/guide-test.md').read_text())
        self.assertIn('../../data/problems/guide-test.md', (page / 'index.md').read_text())
        self.assertIn('href="../../data/problems/guide-test.md"', rendered)
        contribution = (site / 'contributing/index.html').read_text()
        self.assertIn('href="../templates/problem.md"', contribution)
        self.assertTrue((site / 'templates/problem.md').is_file())
        self.assertIn('临时排查指南', (site / 'index.html').read_text())
        self.assertIn('data/problems/guide-test.md', (site / 'llms.txt').read_text())
        self.assertIn('检索样例', (site / 'llms.txt').read_text())
        self.assertIn('problems/guide-test/', (site / 'sitemap.xml').read_text())
        self.assertIn('protocols/protocol-test/', manifest['routes'])
        catalog = json.loads((site / 'catalog.json').read_text())
        item = next(p for p in catalog['problems'] if p['id'] == 'guide-test')
        self.assertEqual(item['aliases'], ['检索样例'])
        self.assertEqual(item, json.loads((page / 'record.json').read_text()))
        self.assertEqual(item['hypotheses'][0]['source_ids'], ['prusa-stringing'])
        self.assertIn('<table>', (site/'protocols/protocol-test/index.html').read_text())
        for package in (site / 'downloads').glob('*.zip'):
            with zipfile.ZipFile(package) as archive:
                for path in (guide, protocol):
                    member = f'{package.stem}/references/repository/{path.relative_to(self.root)}'
                    self.assertEqual(archive.read(member), path.read_bytes())
        guide.write_text(guide.read_text().replace('观察**细节**', '观察**新细节**').replace('检索样例', '新的俗称'))
        updated = build_site(self.root)
        self.assertNotEqual(manifest['knowledge_hash'], updated['knowledge_hash'])
        self.assertIn('<strong>新细节</strong>', (page / 'index.html').read_text())
        reading_copy = (site / 'data/problems/guide-test.md').read_text()
        self.assertIn('观察**新细节**', reading_copy)
        self.assertIn('https://help.prusa3d.com/', reading_copy)
        index = (site / 'llms.txt').read_text()
        self.assertIn('新的俗称', index)
        self.assertNotIn('检索样例', index)

        # An older JSON checkout and a Markdown checkout can each be read,
        # but a second editable record for the same ID must fail.
        guide.with_suffix('.json').write_text(json.dumps(item))
        self.assertIn('duplicate_id', {f['code'] for f in validate_repository(self.root)})

    def test_private_history_stays_local_and_works_from_distributed_skill(self):
        secret_title = f'private-fixture-{Path(self.temp.name).name}'

        def cli(root, *args):
            return subprocess.run(
                [sys.executable, str(root / 'tools/printlab.py'), *args], cwd=root,
                capture_output=True, text=True,
            )

        def create(root, experiment_id):
            return cli(root, 'new-experiment', '--id', experiment_id, '--title', secret_title)

        unfinished = self.root / 'data/problems/work-in-progress.md'
        unfinished.write_text('# Unfinished, unrelated article')
        self.assertEqual(create(self.root, 'local-only').returncode, 0)
        unfinished.unlink()
        plan_path = self.root / '.local/experiments/local-only.json'
        plan = json.loads(plan_path.read_text())
        _, relative_path = read_public_library(self.root).records['protocol'][plan['protocol_id']]
        protocol = self.root / relative_path
        revision = 'sha256:' + hashlib.sha256(protocol.read_bytes()).hexdigest()
        self.assertEqual(plan['versions']['protocol_revision'], {'value': revision, 'unknown_reason': None})
        checked = cli(self.root, 'validate', '--local')
        self.assertEqual(json.loads(checked.stdout)['checked_records'], 1)
        plan['status'] = 'completed'
        plan_path.write_text(json.dumps(plan))
        for command in (('validate', '--local'), ('history', '--status', 'planned')):
            rejected = cli(self.root, *command)
            self.assertNotEqual(rejected.returncode, 0)
            payload = json.loads(rejected.stdout)
            self.assertTrue(payload['findings'])
            self.assertNotIn('records', payload)
        self.assertEqual(cli(self.root, 'validate').returncode, 0)

        site = self.root / 'dist'
        for parent in ('website/assets', 'skills/print-diagnose'):
            nested = self.root / parent / '.local' / 'experiments'
            nested.mkdir(parents=True)
            (nested / 'draft.json').write_bytes(plan_path.read_bytes())
        private_skill = self.root / 'skills/.local/SKILL.md'
        private_skill.parent.mkdir()
        private_skill.write_text(secret_title)
        build_site(self.root, site_url='https://printlab.example')
        for output in site.rglob('*'):
            if output.is_file() and output.suffix != '.zip':
                self.assertNotIn(secret_title.encode(), output.read_bytes())
        unpacked = Path(self.temp.name) / 'download'
        packages = list((site / 'downloads').glob('*.zip'))
        self.assertEqual({p.stem for p in packages}, {'print-diagnose', 'printlab-maintain'})
        for package in packages:
            with zipfile.ZipFile(package) as archive:
                self.assertFalse(any('.local' in Path(name).parts for name in archive.namelist()))
                self.assertFalse(any(secret_title.encode() in archive.read(name) for name in archive.namelist()))
                if package.stem == 'print-diagnose':
                    archive.extractall(unpacked)
        snapshot = unpacked / 'print-diagnose/references/repository'
        self.assertEqual(json.loads(cli(snapshot, 'history').stdout)['records'], [])
        self.assertEqual(create(snapshot, 'download-plan').returncode, 0)
        row, = json.loads(cli(snapshot, 'history', '--status', 'planned').stdout)['records']
        self.assertEqual(row['id'], 'download-plan')
        self.assertTrue((snapshot / row['path']).is_file())
        self.assertEqual(row['observations'], [])
        drafts = snapshot / '.local/experiments'
        drafts.rename(snapshot / '.local/previous')
        drafts.symlink_to(snapshot / 'data/experiments', target_is_directory=True)
        self.assertNotEqual(create(snapshot, 'misdirected').returncode, 0)
        self.assertFalse((snapshot / 'data/experiments/misdirected.json').exists())

    def test_replacing_tools_keeps_private_project_history(self):
        temp = Path(self.temp.name)
        project = temp / 'my prints'
        project.mkdir()

        def run(tool_root, *args):
            return subprocess.run(
                [sys.executable, str(tool_root / 'tools/printlab.py'), *args],
                cwd=project, capture_output=True, text=True,
            )

        args = ('new-experiment', '--workspace', '.', '--id', 'my-plan', '--title', 'Temporary draft')
        created = run(self.root, *args)
        self.assertEqual(created.returncode, 0, created.stderr)
        plan = project / '.local/experiments/my-plan.json'
        original = plan.read_bytes()
        self.assertFalse((self.root / '.local').exists())
        self.assertEqual((project / '.local/.gitignore').read_text(), '*\n')

        version = self.root / 'project.json'
        version.write_text(json.dumps({**json.loads(version.read_text()), 'version': 'next-test-version'}))
        packages = temp / 'packages'
        package_skills(self.root, packages)
        with zipfile.ZipFile(packages / 'print-diagnose.zip') as archive:
            archive.extractall(temp / 'replacement')
        replacement = temp / 'replacement/print-diagnose/references/repository'
        history = run(replacement, 'history', '--workspace', '.', '--status', 'planned')
        self.assertEqual(history.returncode, 0, history.stderr)
        row, = json.loads(history.stdout)['records']
        self.assertEqual(project / row['path'], plan)
        checked = run(replacement, 'validate', '--local', '--workspace', '.')
        self.assertEqual(json.loads(checked.stdout)['checked_records'], 1)
        self.assertNotEqual(run(replacement, *args).returncode, 0)
        self.assertEqual(plan.read_bytes(), original)
        self.assertFalse((replacement / '.local').exists())
        self.assertNotEqual(run(replacement, 'validate', '--workspace', '.').returncode, 0)
        self.assertNotEqual(run(replacement, 'history', '--workspace', 'missing').returncode, 0)

    def test_unconfigured_origin_is_not_indexable(self):
        result=build_site(self.root)
        self.assertFalse(result['indexable'])
        self.assertIn('Disallow: /',(self.root/'dist/robots.txt').read_text())
        self.assertNotIn('rel="canonical"',(self.root/'dist/index.html').read_text())

    def test_data_is_escaped_and_json_ld_cannot_close_script(self):
        p, _ = next(iter(read_public_library(self.root).records['problem'].values()))
        p['id'] = 'escaped-title'
        p['title']='</script><script>alert(1)</script>'
        (self.root/'data/problems/escaped-title.json').write_text(json.dumps(p))
        build_site(self.root,site_url='https://printlab.example')
        page=(self.root/'dist/problems/escaped-title/index.html').read_text()
        self.assertNotIn('<script>alert(1)</script>',page)
        self.assertIn('&lt;script&gt;',page)

    def test_canonical_url_rejects_untrusted_schemes(self):
        for value in ['javascript:alert(1)','https://user:secret@example.com','https://example.com/?draft=1']:
            with self.assertRaises(ValueError):safe_site_url(value)


if __name__=='__main__':unittest.main()
