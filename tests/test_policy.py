import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from change_guard import assess_changes
from policy_gate import approve_for_head


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.base=Path(self.temp.name)/'base';self.candidate=Path(self.temp.name)/'candidate'
        for root in [self.base,self.candidate]:
            (root/'governance').mkdir(parents=True);(root/'governance/policy.json').write_bytes((ROOT/'governance/policy.json').read_bytes())
    def tearDown(self):self.temp.cleanup()
    def test_candidate_cannot_relax_its_own_rules(self):
        p = self.candidate / 'governance/policy.json'
        policy = json.loads(p.read_text())
        policy['development_files'].extend(['governance/policy.json', 'tools/policy_gate.py'])
        p.write_text(json.dumps(policy))
        self.write_file(self.candidate, 'tools/policy_gate.py', 'changed policy tool')
        reasons = assess_changes(self.base, self.candidate)['reasons']
        self.assertEqual({item['path'] for item in reasons}, {'governance/policy.json', 'tools/policy_gate.py'})
    def test_append_only_experiment_record(self):
        for root in [self.base,self.candidate]:
            (root/'data/experiments').mkdir(parents=True);(root/'data/experiments/run.json').write_text('{}')
        (self.candidate/'data/experiments/run.json').write_text('{"changed":true}')
        self.assertTrue(assess_changes(self.base,self.candidate)['requires_review'])
    def test_new_data_is_ordinary(self):
        (self.candidate/'data/problems').mkdir(parents=True);(self.candidate/'data/problems/new.json').write_text('{}')
        self.assertFalse(assess_changes(self.base,self.candidate)['requires_review'])

    def write_file(self, root, name, content):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
        return path

    def test_one_feature_pr_can_edit_the_site_docs_and_guidance(self):
        for name in ('README.md', 'docs/printing-guide.md', 'data/problems/stringing.md',
                     'data/protocols/flow-comparison.json', 'website/app.js', 'tools/site_views.py'):
            self.write_file(self.base, name, 'original')
            self.write_file(self.candidate, name, 'updated')
        self.write_file(self.candidate, 'docs/new-guide.md', 'new guide')
        self.write_file(self.candidate, 'website/assets/search.js', 'new feature')
        self.write_file(self.candidate, 'tests/features/test_site.py', 'new test')
        self.write_file(self.base, 'website/old.css', 'old style')
        report = assess_changes(self.base, self.candidate)
        self.assertEqual(len(report['changes']), 10)
        self.assertEqual(report['reasons'], [])

    def test_development_files_do_not_exempt_protected_changes(self):
        self.write_file(self.candidate, 'website/index.html', 'ordinary page')
        for name in ('governance/new-rule.json', '.github/workflows/validate.yml', '.github/CODEOWNERS',
                     'tools/policy_gate.py', 'tools/knowledge.py', 'tools/printlab.py', 'tools/validate.py', 'tools/build.py',
                     'tests/test_policy.py', 'schemas/problem.schema.json', 'requirements.txt', 'wrangler.toml',
                     'evals/cases.json', 'skills/printlab-maintain/SKILL.md', 'docs/governance.md',
                     'docs/deployment.md', 'docs/AGENTS.md', 'website/_worker.js', 'website/_headers',
                     'website/functions/api.js', 'docs/.github/guide.md', 'tests/features/__init__.py',
                     'tests/features/test-bad-name.py', 'new-unclassified-file'):
            with self.subTest(path=name):
                path = self.write_file(self.candidate, name, 'protected change')
                reasons = assess_changes(self.base, self.candidate)['reasons']
                self.assertEqual([reason['path'] for reason in reasons], [name])
                path.unlink()

    def test_project_metadata_can_be_released_without_changing_policy_or_destinations(self):
        meta = {'version': '1.0.0', 'description': 'old', 'knowledge_version': '1',
                'policy_version': '1.1.0', 'site_url': None}
        self.write_file(self.base, 'project.json', json.dumps(meta))
        updated = dict(meta, version='1.0.1', description='new', knowledge_version='2')
        self.write_file(self.candidate, 'project.json', json.dumps(updated))
        self.assertFalse(assess_changes(self.base, self.candidate)['requires_review'])
        for protected in (dict(updated, policy_version='2.0.0'), dict(updated, site_url='https://example.org'),
                          dict(updated, future_field=True), {k: v for k, v in updated.items() if k != 'site_url'},
                          {k: v for k, v in updated.items() if k != 'version'}, []):
            with self.subTest(project=protected):
                self.write_file(self.candidate, 'project.json', json.dumps(protected))
                self.assertTrue(assess_changes(self.base, self.candidate)['requires_review'])

    def test_evidence_and_published_record_removals_still_require_review(self):
        for name in ('data/evidence/photo.png', 'data/experiments/run.json', 'data/problems/published.md',
                     'data/protocols/published.md', 'data/sources.md'):
            with self.subTest(path=name):
                self.write_file(self.base, name, 'original')
                if name.startswith(('data/evidence/', 'data/experiments/')):
                    self.write_file(self.candidate, name, 'changed')
                    self.assertTrue(assess_changes(self.base, self.candidate)['requires_review'])
                    (self.candidate / name).unlink()
                self.assertTrue(assess_changes(self.base, self.candidate)['requires_review'])
                (self.base / name).unlink()

    def test_symlink_in_ordinary_website_assets_requires_review(self):
        path = self.candidate / 'website/logo.svg'
        path.parent.mkdir()
        path.symlink_to('other.svg')
        self.assertTrue(assess_changes(self.base, self.candidate)['requires_review'])

    def test_existing_feature_tests_require_review_to_edit_or_remove(self):
        name = 'tests/features/test_site.py'
        self.write_file(self.base, name, 'original test')
        test = self.write_file(self.candidate, name, 'modified test')
        self.assertTrue(assess_changes(self.base, self.candidate)['requires_review'])
        test.unlink()
        self.assertTrue(assess_changes(self.base, self.candidate)['requires_review'])

    def test_tracked_ignored_files_and_submodules_receive_a_review(self):
        for root in (self.base, self.candidate):
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            self.write_file(root, '.gitignore', '__pycache__/\n')
        name = 'website/__pycache__/old.js'
        self.write_file(self.candidate, name, 'fixture')
        subprocess.run(['git', '-C', str(self.candidate), 'add', '-f', name], check=True)
        subprocess.run(['git', '-C', str(self.candidate), 'update-index', '--add', '--cacheinfo',
                        f'160000,{"1" * 40},website/icons'], check=True)
        reasons = assess_changes(self.base, self.candidate)['reasons']
        self.assertEqual({reason['path'] for reason in reasons}, {name, 'website/icons'})

    def test_website_file_permission_change_requires_review(self):
        name = 'website/assets/site.js'
        self.write_file(self.base, name, 'same content').chmod(0o644)
        self.write_file(self.candidate, name, 'same content').chmod(0o755)
        self.assertTrue(assess_changes(self.base, self.candidate)['requires_review'])

    def test_check_reports_a_failed_feature_test(self):
        for name in ('data', 'schemas'):
            shutil.copytree(ROOT / name, self.candidate / name)
        self.write_file(self.candidate, 'tests/test_baseline.py',
                        'import unittest\nclass Baseline(unittest.TestCase):\n'
                        '    def test_baseline(self):\n        self.assertEqual(1 + 1, 2)\n')
        self.write_file(self.candidate, 'tests/features/test_feature.py',
                        'import unittest\nclass Feature(unittest.TestCase):\n'
                        '    def test_feature(self):\n        self.fail("feature assertion reported")\n')
        result = subprocess.run(
            [sys.executable, str(ROOT / 'tools/printlab.py'), '--root', str(self.candidate), 'check'],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('AssertionError: feature assertion reported', result.stderr)
    def test_record_directory_cannot_smuggle_executable_files(self):
        (self.candidate/'data/problems').mkdir(parents=True);(self.candidate/'data/problems/payload.py').write_text('print(1)')
        self.assertTrue(assess_changes(self.base,self.candidate)['requires_review'])
    def test_markdown_scope_and_source_append_review(self):
        for group in ('problems', 'protocols', 'experiments'):
            path = self.candidate / 'data' / group / 'new.md'
            path.parent.mkdir(parents=True)
            path.write_text('Markdown test')
            self.assertEqual(assess_changes(self.base, self.candidate)['requires_review'], group == 'experiments')
            path.unlink()
        for root in (self.base, self.candidate):
            (root / 'data').mkdir(exist_ok=True)
            (root / 'data/sources.md').write_text('| original source |\n')
        path = self.candidate / 'data/sources.md'
        path.write_text('| original source |\n| added source |\n')
        self.assertFalse(assess_changes(self.base, self.candidate)['requires_review'])
        path.write_text('| altered source |\n| added source |\n')
        self.assertTrue(assess_changes(self.base, self.candidate)['requires_review'])
    def test_existing_source_cannot_change_without_review(self):
        for root in [self.base,self.candidate]:
            (root/'data').mkdir();(root/'data/sources.json').write_text('[{"id":"source-a","url":"https://example.org/original"}]')
        (self.candidate/'data/sources.json').write_text('[{"id":"source-a","url":"https://example.org/replaced"}]')
        self.assertTrue(assess_changes(self.base,self.candidate)['requires_review'])
    def test_source_append_is_ordinary(self):
        for root in [self.base,self.candidate]:
            (root/'data').mkdir();(root/'data/sources.json').write_text('[{"id":"source-a"}]')
        (self.candidate/'data/sources.json').write_text('[{"id":"source-a"},{"id":"source-b"}]')
        self.assertFalse(assess_changes(self.base,self.candidate)['requires_review'])
    def test_symlink_target_changes_are_detected(self):
        (self.base/'link').symlink_to('old');(self.candidate/'link').symlink_to('new')
        report=assess_changes(self.base,self.candidate)
        self.assertTrue(report['changes']);self.assertTrue(report['requires_review'])
    def test_old_approval_or_untrusted_author_does_not_pass(self):
        comments=[{'body':'PrintLab-Approve: old','user':{'login':'owner','type':'User'}},{'body':'PrintLab-Approve: current','user':{'login':'other','type':'User'}}]
        self.assertFalse(approve_for_head(comments,'current',['owner'],'PrintLab-Approve:'))
        comments.append({'body':'PrintLab-Approve: current','user':{'login':'owner','type':'User'}})
        self.assertTrue(approve_for_head(comments,'current',['owner'],'PrintLab-Approve:'))
