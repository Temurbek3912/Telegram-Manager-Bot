"""Капча для новых участников — простая арифметика, не reCAPTCHA.

Решение: арифметика с вариантами ответа, а не "нажми единственную кнопку
'Я не робот'". Кнопка-пустышка отсекает только полностью примитивных ботов,
которые часто как раз умеют жать первую попавшуюся кнопку; арифметика с 2-3
вариантами почти так же проста для живого человека, но требует от бота хотя
бы минимальной логики. Осознанно не подключаем внешние сервисы (Google
reCAPTCHA и т.п.) — это новая внешняя зависимость и трафик на сторону ради
второстепенной защиты; своя капча полностью достаточна для контекста
"группа сада/школы", а не публичного канала с миллионом подписчиков.
"""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass
class Captcha:
    question: str
    correct_answer: int
    options: list[int]


def generate_math_captcha() -> Captcha:
    a, b = random.randint(1, 9), random.randint(1, 9)
    operator = random.choice(["+", "-"])
    if operator == "-" and b > a:
        a, b = b, a  # избегаем отрицательных ответов — так проще для родителей

    correct = a + b if operator == "+" else a - b

    distractors: set[int] = set()
    while len(distractors) < 2:
        candidate = correct + random.choice([-3, -2, -1, 1, 2, 3])
        if candidate != correct and candidate >= 0:
            distractors.add(candidate)

    options = [correct, *distractors]
    random.shuffle(options)
    return Captcha(question=f"{a} {operator} {b} = ?", correct_answer=correct, options=options)
