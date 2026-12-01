"""Functional coverage: adding data must add every public discovery surface."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build import build_site, safe_site_url


class DataDrivenBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)/'repository'
        shutil.copytree(ROOT,self.root,ignore=shutil.ignore_patterns('.git','.local','dist','releases','__pycache__','.venv','.openai'))
    def tearDown(self):self.temp.cleanup()

    def test_added_data_appears_in_pages_index_markdown_sitemap_and_skill(self):
        first=next((self.root/'data/problems').glob('*.json'))
        p=json.loads(first.read_text());p['id']='new-data-without-code-changes';p['title']='新增数据验证';p['evidence']['experiment_ids']=[]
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

    def test_unconfigured_origin_is_not_indexable(self):
        result=build_site(self.root)
        self.assertFalse(result['indexable'])
        self.assertIn('Disallow: /',(self.root/'dist/robots.txt').read_text())
        self.assertNotIn('rel="canonical"',(self.root/'dist/index.html').read_text())

    def test_data_is_escaped_and_json_ld_cannot_close_script(self):
        pth=next((self.root/'data/problems').glob('*.json'));p=json.loads(pth.read_text());p['title']='</script><script>alert(1)</script>'
        pth.write_text(json.dumps(p));build_site(self.root,site_url='https://printlab.example')
        page=(self.root/'dist/problems'/p['id']/'index.html').read_text()
        self.assertNotIn('<script>alert(1)</script>',page)
        self.assertIn('&lt;script&gt;',page)

    def test_canonical_url_rejects_untrusted_schemes(self):
        for value in ['javascript:alert(1)','https://user:secret@example.com','https://example.com/?draft=1']:
            with self.assertRaises(ValueError):safe_site_url(value)


if __name__=='__main__':unittest.main()
