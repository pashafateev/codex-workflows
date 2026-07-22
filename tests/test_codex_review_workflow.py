from pathlib import Path
import unittest


WORKFLOW = Path(__file__).parents[1] / ".github/workflows/codex-review.yml"


class CodexReviewWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.workflow = WORKFLOW.read_text()

    def test_checkout_fetches_merge_parents_without_persisting_credentials(self) -> None:
        checkout_start = self.workflow.index("      - uses: actions/checkout@v5")
        initialize_start = self.workflow.index(
            "      - name: Initialize Codex feedback artifact"
        )
        checkout_block = self.workflow[checkout_start:initialize_start]

        self.assertIn("          fetch-depth: 2\n", checkout_block)
        self.assertIn("          persist-credentials: false\n", checkout_block)
        self.assertNotIn("      - name: Pre-fetch PR refs\n", self.workflow)

    def test_missing_api_key_fails_the_review(self) -> None:
        check_start = self.workflow.index("      - name: Check OpenAI API key")
        checkout_start = self.workflow.index("      - uses: actions/checkout@v5")
        check_block = self.workflow[check_start:checkout_start]

        self.assertIn('echo "::error::OPENAI_API_KEY is not configured."', check_block)
        self.assertIn("            exit 1\n", check_block)
        self.assertNotIn("skipping Codex review", check_block)

    def test_artifact_is_initialized_even_after_an_earlier_failure(self) -> None:
        initialize_start = self.workflow.index(
            "      - name: Initialize Codex feedback artifact"
        )
        setup_start = self.workflow.index("      - name: Set up latest Codex CLI")
        initialize_block = self.workflow[initialize_start:setup_start]

        self.assertIn("        if: always()\n", initialize_block)


if __name__ == "__main__":
    unittest.main()
