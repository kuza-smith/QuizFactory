import json
import unittest
from pathlib import Path

from adaptive import (
    CATEGORIES,
    DIFFICULTIES,
    empty_adaptation,
    get_weights,
    select_questions,
    update_adaptation,
)


PROJECT_DIR = Path(__file__).resolve().parents[1]


class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        with (PROJECT_DIR / "questions.json").open("r", encoding="utf-8") as file:
            self.questions = json.load(file)

    def test_question_bank_distribution(self):
        self.assertEqual(len(self.questions), 270)
        self.assertEqual(len({item["question"] for item in self.questions}), 270)
        for category in CATEGORIES:
            for difficulty in DIFFICULTIES:
                count = sum(
                    item["category"] == category and item["difficulty"] == difficulty
                    for item in self.questions
                )
                self.assertEqual(count, 15)

    def test_initial_weights_are_neutral(self):
        category_weights, difficulty_weights, overall = get_weights(empty_adaptation())
        self.assertTrue(all(weight == 1.0 for weight in category_weights.values()))
        self.assertTrue(all(weight == 1.0 for weight in difficulty_weights.values()))
        self.assertIsNone(overall)

    def test_low_category_accuracy_increases_category_weight(self):
        adaptation = empty_adaptation()
        quiz = [
            {"category": "Наука", "difficulty": "Лёгкий", "answer": "да"},
            {"category": "Наука", "difficulty": "Лёгкий", "answer": "да"},
        ]
        adaptation = update_adaptation(adaptation, quiz, {0: "нет", 1: "да"})
        category_weights, _, _ = get_weights(adaptation)
        self.assertGreater(category_weights["Наука"], category_weights["История"])

    def test_low_overall_accuracy_favors_easy_questions(self):
        adaptation = empty_adaptation()
        quiz = [
            {"category": "Наука", "difficulty": "Средний", "answer": "да"},
            {"category": "История", "difficulty": "Сложный", "answer": "да"},
        ]
        adaptation = update_adaptation(adaptation, quiz, {0: "нет", 1: "нет"})
        _, difficulty_weights, _ = get_weights(adaptation)
        self.assertGreater(difficulty_weights["Лёгкий"], difficulty_weights["Сложный"])

    def test_high_overall_accuracy_favors_hard_questions(self):
        adaptation = empty_adaptation()
        quiz = [
            {"category": "Наука", "difficulty": "Лёгкий", "answer": "да"}
            for _ in range(5)
        ]
        adaptation = update_adaptation(adaptation, quiz, {i: "да" for i in range(5)})
        _, difficulty_weights, _ = get_weights(adaptation)
        self.assertGreater(difficulty_weights["Сложный"], difficulty_weights["Лёгкий"])

    def test_selection_has_requested_count_and_no_duplicates(self):
        selected = select_questions(self.questions, 15, empty_adaptation())
        self.assertEqual(len(selected), 15)
        self.assertEqual(len({item["question"] for item in selected}), 15)

    def test_answers_are_saved_in_statistics(self):
        adaptation = empty_adaptation()
        quiz = [{"category": "Кино", "difficulty": "Сложный", "answer": "верно"}]
        adaptation = update_adaptation(adaptation, quiz, {0: "верно"})
        self.assertEqual(adaptation["overall"], {"answered": 1, "correct": 1})
        self.assertEqual(adaptation["categories"]["Кино"], {"answered": 1, "correct": 1})
        self.assertEqual(adaptation["difficulties"]["Сложный"], {"answered": 1, "correct": 1})


if __name__ == "__main__":
    unittest.main()
