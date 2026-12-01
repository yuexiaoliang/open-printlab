import json
from pathlib import Path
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
        p=self.candidate/'governance/policy.json';policy=json.loads(p.read_text());policy['ordinary_prefixes']=[''];p.write_text(json.dumps(policy))
        self.assertTrue(assess_changes(self.base,self.candidate)['requires_review'])
    def test_append_only_experiment_record(self):
        for root in [self.base,self.candidate]:
            (root/'data/experiments').mkdir(parents=True);(root/'data/experiments/run.json').write_text('{}')
        (self.candidate/'data/experiments/run.json').write_text('{"changed":true}')
        self.assertTrue(assess_changes(self.base,self.candidate)['requires_review'])
    def test_new_data_is_ordinary(self):
        (self.candidate/'data/problems').mkdir(parents=True);(self.candidate/'data/problems/new.json').write_text('{}')
        self.assertFalse(assess_changes(self.base,self.candidate)['requires_review'])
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
