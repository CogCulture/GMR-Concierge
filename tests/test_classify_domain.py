"""Regression test: every pre-authored question in qa_data.json must clear the
out-of-scope guardrail. Run after any change to classify_domain().

    python -m unittest tests.test_classify_domain
"""
import os
import sys
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from qa_engine import classify_domain, load_qa_data


def _all_questions() -> list:
    data = load_qa_data()
    return [
        qa["question"]
        for category in data.get("categories", [])
        for qa in category.get("qa_pairs", [])
        if qa.get("question")
    ]


class TestClassifyDomainOnQaData(unittest.TestCase):
    def test_no_pre_authored_question_is_declined(self):
        questions = _all_questions()
        self.assertTrue(questions, "qa_data.json has no questions to test against")
        declined = [q for q in questions if classify_domain(q) == "out_of_scope"]
        self.assertEqual(declined, [], f"classify_domain wrongly declined: {declined}")

    def test_domain_distribution(self):
        questions = _all_questions()
        distribution = Counter(classify_domain(q) for q in questions)
        print(f"\nDomain distribution over {len(questions)} qa_data.json questions:")
        for domain, count in distribution.most_common():
            print(f"  {domain}: {count}")


if __name__ == "__main__":
    unittest.main()
