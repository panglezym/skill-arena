import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import arena

ROOT = Path(__file__).resolve().parents[1]


class ArenaTest(unittest.TestCase):
    def setUp(self):
        self.suite = arena.load(ROOT/'examples/suite.json')
        self.sample = arena.load(ROOT/'examples/receipts.json')

    def run_fixture(self):
        return arena.experiment(self.suite,'test',lambda p:{'labels':['login'], 'tokens':42},'fixture',2)

    def test_pinned_scores(self):
        arena.validate_report(self.sample)
        cases=self.sample['cases']
        self.assertEqual(sum(c['total'] for c in cases),50)
        for a,want in [('a',[49,73,101]),('b',[50,80,88])]:
            self.assertEqual([sum(c[a][k] for c in cases) for k in ['hits','scope','count']],want)

    def test_alternating_order_and_no_answer_keys(self):
        requests=[]
        def fake(p):
            requests.append(p)
            return {'labels':[]}
        obj=arena.experiment(self.suite,'sample skill',fake,'test',2)
        self.assertEqual(len(requests),16)
        self.assertEqual([bool(p['skill']) for p in requests[:4]],[False,True,True,False])
        for a,b in zip(requests[::2],requests[1::2]):
            self.assertEqual(set(a),{'input','skill','task'})
            self.assertEqual(a['input'],b['input'])
            self.assertEqual(a['task'],b['task'])
        self.assertIsNone(obj['cost']['b']['tokens'])
        arena.validate_report(obj)

    def test_bad_predictions(self):
        for bad in [True, 'one', ['one','one'], [''],[1],{}]:
            with self.assertRaises(ValueError):arena.score(['one'],bad)

    def test_false_positive_and_miss(self):
        self.assertEqual(arena.score(['x','z'],['x','y']),{'hits':1,'scope':1,'count':2})

    def test_duplicate_case(self):
        self.suite['cases'].append(self.suite['cases'][0])
        with self.assertRaises(ValueError):arena.validate_suite(self.suite)

    def test_render_escapes_untrusted_text(self):
        obj=self.run_fixture()
        obj['title']='</script><script>alert(1)</script>'
        page=arena.render(obj)
        self.assertNotIn(obj['title'],page)
        self.assertIn(r'\u003c/script',page)

    def test_no_forged_archive(self):
        self.sample['cases'][0]['b']['hits']=2
        with self.assertRaises(ValueError):arena.render(self.sample)

    def test_detect_corrupt_results(self):
        for field in ('hits','count','trials','tokens'):
            obj=self.run_fixture()
            r=obj['cases'][1]['b']
            if field=='trials':r['trials'].pop()
            elif field=='tokens':obj['cost']['a']['tokens']=41
            else:r[field]=0
            with self.assertRaises(ValueError):arena.render(obj)

    def test_runner_error_is_not_a_zero_score(self):
        with self.assertRaisesRegex(ValueError,'arm B trial 1'):
            arena.experiment(self.suite,'s',lambda p: {} if p['skill'] else {'labels':[]},'fixture')

    def test_https_or_loopback(self):
        for u in ('file:///etc/hosts','http://not.local','https://who:secret@example.com'):
            with self.assertRaises(ValueError):arena.chat_runner(u,'m',1)

    def test_chat_without_network(self):
        with patch('arena.request.build_opener') as opener,patch.dict('arena.os.environ',{'ARENA_API_KEY':'test-key'}):
            response=opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value=json.dumps({'choices':[{'message':{'content':'{"labels":["login"]}'}}],'usage':{'total_tokens':12}}).encode()
            r=arena.chat_runner('https://example.test/chat','model',10)
            self.assertEqual(r({'task':'tag','skill':'excerpt','input':'reset'}),{'labels':['login'],'tokens':12})
            req=opener.return_value.open.call_args.args[0]
            self.assertIn('excerpt',json.loads(req.data)['messages'][0]['content'])
            self.assertEqual(req.get_header('Authorization'),'Bearer test-key')

    def test_existing_results_are_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            p=subprocess.run([sys.executable,str(ROOT/'arena.py'),'report',str(ROOT/'examples/receipts.json'),'--out',folder],capture_output=True)
            self.assertNotEqual(p.returncode,0)
            self.assertIn(b'already exists',p.stderr)
            self.assertEqual(list(Path(folder).iterdir()),[])

    def test_end_to_end_adapter(self):
        data=arena.experiment(self.suite,(ROOT/'examples/skill.md').read_text(),arena.local_runner(ROOT/'examples/fixture.py',10),'fixture')
        self.assertEqual([sum(c[k]['hits'] for c in data['cases']) for k in 'ab'],[1,5])
        self.assertIn('Support routing',arena.render(data))
