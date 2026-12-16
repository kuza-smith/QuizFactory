"""Simple adaptive question selection for QuizFactory."""

import random

CATEGORIES = ["Наука", "История", "География", "Кино", "Спорт", "Технологии"]
DIFFICULTIES = ["Лёгкий", "Средний", "Сложный"]


def empty_adaptation():
    return {
        "version": 1,
        "overall": {"answered": 0, "correct": 0},
        "categories": {
            name: {"answered": 0, "correct": 0} for name in CATEGORIES
        },
        "difficulties": {
            name: {"answered": 0, "correct": 0} for name in DIFFICULTIES
        },
    }


def normalize_adaptation(data):
    """Fill missing fields so an older or incomplete file does not break the app."""
    result = empty_adaptation()
    if not isinstance(data, dict):
        return result

    for section in ("overall", "categories", "difficulties"):
        if section not in data or not isinstance(data[section], dict):
            continue
        if section == "overall":
            names = ["overall"]
            source = {"overall": data[section]}
            target = {"overall": result[section]}
        else:
            names = list(result[section])
            source = data[section]
            target = result[section]

        for name in names:
            values = source.get(name, {})
            if not isinstance(values, dict):
                continue
            for key in ("answered", "correct"):
                value = values.get(key, 0)
                if isinstance(value, int) and value >= 0:
                    target[name][key] = value

    return result


def accuracy(stats):
    if stats["answered"] == 0:
        return None
    return stats["correct"] / stats["answered"]


def get_weights(adaptation):
    """Weak categories get more questions; difficulty follows overall accuracy."""
    adaptation = normalize_adaptation(adaptation)
    category_weights = {}
    for category, stats in adaptation["categories"].items():
        result = accuracy(stats)
        category_weights[category] = 1.0 if result is None else round(1 + (1 - result), 2)

    overall_accuracy = accuracy(adaptation["overall"])
    if overall_accuracy is None:
        difficulty_weights = {name: 1.0 for name in DIFFICULTIES}
    elif overall_accuracy < 0.5:
        difficulty_weights = {"Лёгкий": 1.8, "Средний": 1.0, "Сложный": 0.6}
    elif overall_accuracy >= 0.8:
        difficulty_weights = {"Лёгкий": 0.6, "Средний": 1.0, "Сложный": 1.8}
    else:
        difficulty_weights = {name: 1.0 for name in DIFFICULTIES}

    return category_weights, difficulty_weights, overall_accuracy


def update_adaptation(adaptation, quiz, answers):
    adaptation = normalize_adaptation(adaptation)
    for index, question in enumerate(quiz):
        user_answer = answers.get(index)
        is_correct = user_answer == question["answer"]
        adaptation["overall"]["answered"] += 1
        adaptation["categories"][question["category"]]["answered"] += 1
        adaptation["difficulties"][question["difficulty"]]["answered"] += 1

        if is_correct:
            adaptation["overall"]["correct"] += 1
            adaptation["categories"][question["category"]]["correct"] += 1
            adaptation["difficulties"][question["difficulty"]]["correct"] += 1

    return adaptation


def select_questions(available, amount, adaptation):
    """Weighted random selection without replacement."""
    category_weights, difficulty_weights, _ = get_weights(adaptation)
    candidates = available.copy()
    selected = []

    while candidates and len(selected) < amount:
        weights = [
            category_weights[question["category"]]
            * difficulty_weights[question["difficulty"]]
            for question in candidates
        ]
        question = random.choices(candidates, weights=weights, k=1)[0]
        selected.append(question)
        candidates.remove(question)

    return selected
