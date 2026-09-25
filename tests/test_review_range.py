"""Exercise the workflow's real range-preparation shell against Git histories."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml


WORKFLOW = Path(__file__).resolve().parents[1] / '.github/workflows/codex-review.yml'


class ReviewRangeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.git('init', '-b', 'main')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.com')
        self.common = self.commit('shared.txt', 'common\n')
        workflow = yaml.safe_load(WORKFLOW.read_text())
        self.steps = workflow['jobs']['codex']['steps']

    def git(self, *args):
        return subprocess.check_output(
            ['git', *args], cwd=self.repo, text=True, stderr=subprocess.PIPE
        ).strip()

    def commit(self, name, content):
        (self.repo / name).write_text(content)
        self.git('add', name)
        self.git('commit', '-m', name)
        return self.git('rev-parse', 'HEAD')

    def prepare(self, base, head):
        step = next(step for step in self.steps if step.get('id') == 'review_range')
        result = subprocess.run(
            ['bash', '-e', '-o', 'pipefail', '-c', step['run']],
            cwd=self.repo, text=True, capture_output=True,
            env={**os.environ, 'PR_BASE_SHA': base, 'PR_HEAD_SHA': head,
                 'GITHUB_OUTPUT': str(self.root / 'outputs'),
                 'RUNNER_TEMP': str(self.root)},
        )
        return result

    def test_diverged_base_does_not_appear_as_pr_deletions(self):
        self.git('switch', '-c', 'feature')
        head = self.commit('podbean.txt', 'new title behavior\n')
        self.git('switch', 'main')
        base = self.commit('auphonic.txt', 'independent fix\n')
        # Reproduce the former comparison's false deletion.
        self.assertIn('D\tauphonic.txt', self.git('diff', '--name-status', base, head))
        self.git('switch', 'feature')
        result = self.prepare(base, head)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f'merge_base={self.common}', (self.root / 'outputs').read_text())
        patch = (self.root / 'codex-review.diff').read_text()
        self.assertIn('podbean.txt', patch)
        self.assertNotIn('auphonic.txt', patch)
        self.assertEqual(self.git('rev-parse', 'HEAD'), head)

    def test_up_to_date_branch_includes_its_changes(self):
        head = self.commit('podbean.txt', 'new title behavior\n')
        result = self.prepare(self.common, head)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('podbean.txt', (self.root / 'codex-review.diff').read_text())

    def test_missing_revision_fails_instead_of_reviewing_wrong_range(self):
        result = self.prepare('a' * 40, self.common)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / 'codex-review.diff').exists())

    def test_unrelated_histories_fail_instead_of_using_base_tip(self):
        self.git('switch', '--orphan', 'unrelated')
        head = self.commit('other.txt', 'unrelated\n')
        result = self.prepare(self.common, head)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / 'codex-review.diff').exists())

    def test_checkout_and_prompt_use_the_same_reviewed_head_and_range(self):
        checkout = next(step for step in self.steps
                        if step.get('uses', '').startswith('actions/checkout@'))
        self.assertEqual(checkout['with']['fetch-depth'], 0)
        self.assertEqual(checkout['with']['ref'], '${{ steps.pr_context.outputs.head_sha }}')
        review = next(step for step in self.steps
                      if step.get('name') == 'Run Codex review with model fallback')
        prompt = review['env']['CODEX_REVIEW_PROMPT']
        self.assertIn('${{ steps.review_range.outputs.merge_base }}', prompt)
        self.assertIn('${{ steps.pr_context.outputs.head_sha }}', prompt)
        self.assertIn('${{ runner.temp }}/codex-review.diff', prompt)
        self.assertNotIn('${{ steps.pr_context.outputs.base_sha }}', prompt)


if __name__ == '__main__':
    unittest.main()
