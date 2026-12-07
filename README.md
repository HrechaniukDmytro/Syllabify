# Syllabify

Освітній проєкт для дослідження силабіфікації англійських слів. Інтерфейс
вебсайту побудований на React і Vite; обчислювальне ядро розробляється окремо
на Python.

## Вебсайт

```powershell
cd frontend
npm install
npm run dev
```

## Обчислювальне ядро та API

Потрібен Python 3.11 або новіший.

```powershell
cd core
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m pip install -r ..\backend\requirements.txt
```

Наразі ядро виконує графемно-фонемне перетворення одного англійського слова
у IPA. API приймає запит `POST /api/pronunciation/` із JSON тілом
`{"word": "beautiful"}` і повертає слово та його транскрипцію IPA.

Запуск API і сайту у двох терміналах:

```powershell
cd backend
..\core\.venv\Scripts\python.exe manage.py runserver 8000
```

```powershell
cd frontend
npm run dev
```

Сайт передає `/api` запити локальному Django API. Поточний прототип повертає
лише транскрипцію; поділ на склади буде додано окремо.
