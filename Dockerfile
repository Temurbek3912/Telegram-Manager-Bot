FROM python:3.12-slim

# Логи сразу попадают в `docker compose logs` (без буферизации stdout),
# .pyc в образе не нужны, pip не хранит кеш и не проверяет своё обновление.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# build-essential — компилятор для insightface: у insightface==0.7.3 на PyPI
# нет готового колеса, он собирается из исходников (Cython-расширение), а
# в python:3.12-slim компилятора нет вообще ("unable to execute 'gcc'").
# libglib2.0-0 и libgomp1 — рантайм-зависимости opencv-python-headless и
# onnxruntime (без них cv2 падает с ImportError при первом импорте).
# libjpeg62-turbo-dev и zlib1g-dev — на случай, если Pillow придётся
# собирать из исходников (обычно ставится готовым колесом и они не нужны).
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libjpeg62-turbo-dev \
    zlib1g-dev \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Шаг 1 — инструменты сборки ДО основного pip install. insightface в
# setup.py сам импортирует numpy и Cython, а в python:3.12 нет ни
# setuptools, ни wheel. Версия numpy берётся из requirements.txt (одна
# строка — один источник правды, без дублирования пина здесь); `tr -d '\r'`
# — на случай, если файл сохранили на Windows с окончаниями строк CRLF.
RUN pip install setuptools wheel Cython "$(grep -E '^numpy==' requirements.txt | tr -d '\r')"

# Шаг 2 — основной набор зависимостей. --no-build-isolation: пакеты,
# которые приходится собирать из исходников (insightface), используют
# numpy/Cython/setuptools из шага 1, а не пустое изолированное окружение,
# где `import numpy` в их setup.py упал бы. Все остальные пакеты ставятся
# готовыми колёсами и от этого флага не зависят.
RUN pip install --no-build-isolation -r requirements.txt

# Код копируем ПОСЛЕ зависимостей: правка кода не сбрасывает кеш самого
# долгого слоя выше. Что именно попадает в образ, определяет .dockerignore
# (без него сюда уехал бы и .env с токеном бота).
COPY . .

CMD ["python", "-m", "app.main"]
