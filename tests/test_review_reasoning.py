"""Check the actual CLI arguments for primary and fallback review attempts."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


WORKFLOW = Path(__file__).resolve().parents[1] / '.github/workflows/codex-review.yml'


class ReviewReasoningTests(unittest.TestCase):
    def test_high_reasoning_reaches_primary_and_fallback(self):
        workflow = yaml.safe_load(WORKFLOW.read_text())
        step = next(step for step in workflow['jobs']['codex']['steps']
                    if step.get('name') == 'Run Codex review with model fallback')
        for fail_primary in (False, True):
            with self.subTest(fail_primary=fail_primary), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / 'codex-review-output').mkdir()
                fake = root / 'codex'
                fake.write_text(f'#!{sys.executable}\n' + '''import json, os, pathlib, sys
args = sys.argv[1:]
with open(os.environ['CALL_LOG'], 'a') as log:
    log.write(json.dumps(args) + '\\n')
sys.stdin.read()
if os.environ['FAIL_PRIMARY'] == '1' and '--model' not in args:
    sys.exit(1)
pathlib.Path(args[args.index('--output-last-message') + 1]).write_text('No findings.\\n')
''')
                fake.chmod(0o755)
                result = subprocess.run(
                    ['bash', '-c', step['run']], cwd=root, capture_output=True, text=True,
                    env={**os.environ, 'PATH': f'{root}:{os.environ["PATH"]}',
                         'GITHUB_WORKSPACE': str(root), 'RUNNER_TEMP': str(root),
                         'CODEX_REVIEW_PROMPT': 'Review the supplied diff.',
                         'CODEX_REVIEW_FALLBACK_MODEL': 'gpt-5.5',
                         'CALL_LOG': str(root / 'calls.jsonl'),
                         'FAIL_PRIMARY': '1' if fail_primary else '0'},
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                calls = [json.loads(line) for line in (root / 'calls.jsonl').read_text().splitlines()]
                self.assertEqual(len(calls), 2 if fail_primary else 1)
                for args in calls:
                    self.assertIn('--config', args)
                    self.assertEqual(args[args.index('--config') + 1], 'model_reasoning_effort="high"')
                if fail_primary:
                    self.assertEqual(calls[1][calls[1].index('--model') + 1], 'gpt-5.5')


if __name__ == '__main__':
    unittest.main()
