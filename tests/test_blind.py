"""Check local challenge structure and optionally compare excerpts against upstream Git."""
import json
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = json.loads((ROOT / 'examples/receipts.json').read_text())
HTML = (ROOT / 'docs/blind.html').read_text()
PAIRS = json.loads(re.search(r'id="pairs">(.+?)</script>', HTML, re.S)[1])
SOURCE = ROOT.parent / 'show-receipts'


class ChallengeTest(unittest.TestCase):
    def test_data(self):
        self.assertIn(ARCHIVE['revision'], HTML)
        ids = [p['id'] for p in PAIRS]
        self.assertEqual(set(ids), {'data-query', 'seat-booking', 'trip-planner-agent'})
        self.assertEqual(len(ids), len(set(ids)))
        for pair in PAIRS:
            self.assertEqual(len(pair['reviews']), 2)
            for text in [pair['name'], pair['claim'], pair['notes']] + [r['text'] for r in pair['reviews']]:
                self.assertEqual(len(text), 2)
                self.assertTrue(all(text))

    @unittest.skipUnless((SOURCE / '.git').exists(), 'Optional local Show Receipts checkout unavailable')
    def test_archived_excerpts(self):
        for pair in PAIRS:
            for arm, review in zip('AB', pair['reviews']):
                path = f"eval/round2/runs/{pair['id']}_{arm}.md"
                report = subprocess.check_output(['git','-C',str(SOURCE),'show',ARCHIVE['revision']+':'+path]).decode()
                self.assertIn(review['text'][1], report.splitlines()[review['line']-1], path)
