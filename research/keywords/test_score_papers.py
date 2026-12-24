import unittest

import score_papers as s


class ScoreTest(unittest.TestCase):
    def setUp(self):
        self.k = s.load()

    def hit(self, title, abstract=""):
        return s.score({"title": title, "abstract": abstract}, self.k)

    def test_finds_state_checking_paper(self):
        sc, m = self.hit("Stale memory in LLM agents", "Agents repeat reads; a content hash avoids the re-read.")
        self.assertIn("Q03", m)
        self.assertGreaterEqual(sc, 3)

    def test_ignores_paper_without_ai_context(self):
        self.assertEqual(self.hit("Cyclone intensity under uncertainty quantification"), (0, {}))

    def test_one_weak_word_in_abstract_is_not_enough(self):
        self.assertNotIn("Q22", self.hit("A study", "We harness an LLM.")[1])

    def test_off_topic_ranks_lower(self):
        self.assertLess(self.hit("Agent memory for robot control")[0], self.hit("Agent memory for LLM work")[0])

    def test_every_question_has_phrases_and_requirements(self):
        self.assertEqual(len(self.k["questions"]), 30)
        for v in self.k["questions"].values():
            self.assertTrue(v["phrases"] and v["requirements"])


if __name__ == "__main__":
    unittest.main()
