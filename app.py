import json
from datetime import datetime
from pathlib import Path

import streamlit as st

from adaptive import (
    CATEGORIES as ADAPTIVE_CATEGORIES,
    DIFFICULTIES as ADAPTIVE_DIFFICULTIES,
    accuracy,
    empty_adaptation,
    get_weights,
    normalize_adaptation,
    select_questions,
    update_adaptation,
)

BASE_DIR = Path(__file__).parent
QUESTIONS_FILE = BASE_DIR / "questions.json"
HISTORY_FILE = BASE_DIR / "history.json"
ADAPTATION_FILE = BASE_DIR / "adaptation.json"
CATEGORIES = ["Наука", "История", "География", "Кино", "Спорт", "Технологии"]
DIFFICULTIES = ["Лёгкий", "Средний", "Сложный"]


def load_json(path, default):
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(path, data):
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def validate_questions(questions):
    if len(questions) != 270:
        raise ValueError(f"В questions.json должно быть 270 вопросов, найдено {len(questions)}.")
    if len({item["question"] for item in questions}) != 270:
        raise ValueError("В банке есть повторяющиеся формулировки.")
    for category in CATEGORIES:
        for difficulty in DIFFICULTIES:
            count = sum(
                1 for item in questions
                if item["category"] == category and item["difficulty"] == difficulty
            )
            if count != 15:
                raise ValueError(f"{category} / {difficulty}: найдено {count}, ожидалось 15.")


def reset_quiz():
    st.session_state.quiz = []
    st.session_state.answers = {}
    st.session_state.current = 0
    st.session_state.finished = False


st.set_page_config(page_title="QuizFactory", page_icon="🧠", layout="centered")
st.title("🧠 QuizFactory")
st.caption("Фабрика тематических викторин")

try:
    questions = load_json(QUESTIONS_FILE, [])
    validate_questions(questions)
except (OSError, json.JSONDecodeError, KeyError, ValueError) as error:
    st.error(f"Ошибка банка вопросов: {error}")
    st.stop()

if "quiz" not in st.session_state:
    reset_quiz()

with st.sidebar:
    st.header("Настройки викторины")
    category = st.selectbox("Категория", ["Любая"] + CATEGORIES)
    difficulty = st.selectbox("Сложность", ["Любая"] + DIFFICULTIES)
    amount = st.selectbox("Количество вопросов", [5, 10, 15])

    if st.button("Начать викторину", type="primary", use_container_width=True):
        available = [
            item for item in questions
            if (category == "Любая" or item["category"] == category)
            and (difficulty == "Любая" or item["difficulty"] == difficulty)
        ]
        if len(available) < amount:
            st.error("Для выбранных параметров недостаточно вопросов.")
        else:
            adaptation = normalize_adaptation(load_json(ADAPTATION_FILE, empty_adaptation()))
            st.session_state.quiz = select_questions(available, amount, adaptation)
            st.session_state.answers = {}
            st.session_state.current = 0
            st.session_state.finished = False
            st.session_state.category = category
            st.session_state.difficulty = difficulty
            st.rerun()

    if st.button("Сбросить текущую викторину", use_container_width=True):
        reset_quiz()
        st.rerun()

quiz_tab, history_tab, adaptation_tab, about_tab = st.tabs(
    ["Викторина", "История", "Адаптация", "О проекте"]
)

with quiz_tab:
    if not st.session_state.quiz:
        st.info("Выберите параметры слева и нажмите «Начать викторину».")
    elif st.session_state.finished:
        quiz = st.session_state.quiz
        answers = st.session_state.answers
        score = sum(answers.get(i) == item["answer"] for i, item in enumerate(quiz))
        percent = round(score / len(quiz) * 100)
        st.subheader("Результат")
        st.metric("Правильные ответы", f"{score} / {len(quiz)}", f"{percent}%")
        if percent >= 80:
            st.success("Отличный результат.")
        elif percent >= 60:
            st.info("Хороший результат.")
        else:
            st.warning("Рекомендуется повторить материал.")

        for i, item in enumerate(quiz):
            user_answer = answers.get(i, "Нет ответа")
            with st.expander(f"Вопрос {i + 1}: {'верно' if user_answer == item['answer'] else 'ошибка'}"):
                st.write(item["question"])
                st.write(f"Ваш ответ: **{user_answer}**")
                st.write(f"Правильный ответ: **{item['answer']}**")
                st.caption(item["explanation"])

        if st.button("Новая викторина"):
            reset_quiz()
            st.rerun()
    else:
        quiz = st.session_state.quiz
        index = st.session_state.current
        item = quiz[index]
        st.progress((index + 1) / len(quiz))
        st.caption(f"Вопрос {index + 1} из {len(quiz)}")
        st.subheader(item["question"])

        old_answer = st.session_state.answers.get(index)
        default_index = item["options"].index(old_answer) if old_answer in item["options"] else 0
        answer = st.radio("Выберите ответ:", item["options"], index=default_index, key=f"answer_{index}")
        st.session_state.answers[index] = answer

        left, middle, right = st.columns(3)
        with left:
            if st.button("← Назад", disabled=index == 0, use_container_width=True):
                st.session_state.current -= 1
                st.rerun()
        with middle:
            if index < len(quiz) - 1:
                if st.button("Далее →", use_container_width=True):
                    st.session_state.current += 1
                    st.rerun()
            else:
                if st.button("Завершить", type="primary", use_container_width=True):
                    score = sum(
                        st.session_state.answers.get(i) == question["answer"]
                        for i, question in enumerate(quiz)
                    )
                    adaptation = normalize_adaptation(
                        load_json(ADAPTATION_FILE, empty_adaptation())
                    )
                    adaptation = update_adaptation(
                        adaptation, quiz, st.session_state.answers
                    )
                    save_json(ADAPTATION_FILE, adaptation)

                    history = load_json(HISTORY_FILE, [])
                    history.append({
                        "date": datetime.now().strftime("%d.%m.%Y %H:%M"),
                        "score": score,
                        "total": len(quiz),
                        "category": st.session_state.category,
                        "difficulty": st.session_state.difficulty
                    })
                    save_json(HISTORY_FILE, history)
                    st.session_state.finished = True
                    st.rerun()
        with right:
            st.caption(f"Ответов: {len(st.session_state.answers)} / {len(quiz)}")

with history_tab:
    st.subheader("История прохождений")
    history = load_json(HISTORY_FILE, [])
    if not history:
        st.info("Завершённых викторин пока нет.")
    else:
        for item in reversed(history):
            st.write(
                f"**{item['date']}** — {item['score']} из {item['total']} "
                f"({item['category']}, {item['difficulty']})"
            )
        if st.button("Очистить историю"):
            save_json(HISTORY_FILE, [])
            st.rerun()


with adaptation_tab:
    st.subheader("Как приложение адаптируется")
    adaptation = normalize_adaptation(
        load_json(ADAPTATION_FILE, empty_adaptation())
    )
    category_weights, difficulty_weights, overall_accuracy = get_weights(adaptation)
    overall = adaptation["overall"]

    if overall["answered"] == 0:
        st.info(
            "Адаптация пока не накопила данных. Пройдите викторину: "
            "ответы будут влиять на подбор следующих вопросов."
        )
    else:
        st.metric(
            "Общая точность ответов",
            f"{round(overall_accuracy * 100)}%",
            f"{overall['correct']} правильных из {overall['answered']}"
        )

    st.markdown("**Влияние результатов по категориям**")
    st.caption(
        "Если точность в категории ниже, её вес увеличивается. "
        "Поэтому в следующих викторинах с категорией «Любая» "
        "вопросы из этой темы будут встречаться чаще."
    )
    category_rows = []
    for name in ADAPTIVE_CATEGORIES:
        stats = adaptation["categories"][name]
        result = accuracy(stats)
        category_rows.append({
            "Категория": name,
            "Ответов": stats["answered"],
            "Точность": "Нет данных" if result is None else f"{round(result * 100)}%",
            "Вес подбора": category_weights[name],
        })
    st.dataframe(category_rows, use_container_width=True, hide_index=True)

    st.markdown("**Влияние общей точности на сложность**")
    st.caption(
        "При точности ниже 50% система чаще выбирает лёгкие вопросы. "
        "При точности от 80% — сложные. В промежутке веса одинаковые. "
        "Если выбрана конкретная сложность, это правило не меняет выбор пользователя."
    )
    difficulty_rows = []
    for name in ADAPTIVE_DIFFICULTIES:
        stats = adaptation["difficulties"][name]
        result = accuracy(stats)
        difficulty_rows.append({
            "Сложность": name,
            "Ответов": stats["answered"],
            "Точность": "Нет данных" if result is None else f"{round(result * 100)}%",
            "Вес подбора": difficulty_weights[name],
        })
    st.dataframe(difficulty_rows, use_container_width=True, hide_index=True)

    st.caption(
        "Вес 1,0 — обычная вероятность; больший вес повышает шанс попадания вопроса "
        "в следующую викторину. Выбор выполняется случайно, без повторения вопросов "
        "внутри одной викторины."
    )
    if st.button("Сбросить параметры адаптации"):
        save_json(ADAPTATION_FILE, empty_adaptation())
        st.rerun()

with about_tab:
    st.subheader("О проекте")
    st.write(
        "QuizFactory — приложение для тематических викторин. "
        "Банк содержит 270 вопросов: 6 категорий × 3 уровня сложности × 15 вопросов."
    )
    st.write("Вопросы, история прохождений и параметры адаптации хранятся в JSON-файлах.")
    st.write("Адаптация учитывает результаты пользователя и меняет веса подбора следующих вопросов.")
