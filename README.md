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

Ядро перетворює англійські слова у IPA та формує попередній поділ на склади
з CV-шаблонами за фонемами CMU та правилом максимального початку. Для ранжування
альтернативних варіантів додано прототип лінійного CRF на вбудованому корпусі
з 23 прикладів; точність моделі потрібно розширювати більшими даними.
API `POST /api/pronunciation/` із тілом `{"word": "beautiful"}`
повертає транскрипцію, поділ і CV-шаблони. API `POST /api/cv-statistics/`
приймає список слів (`{"words": ["beautiful", "computer"]}`) та повертає
послідовність CV-шаблонів, їхні частоти, позиції і відстані між повтореннями.
Сайт також візуалізує частоти шаблонів горизонтальною діаграмою.
Один звіт обмежений 50 словами; у вебінтерфейсі список можна імпортувати з
TXT-файлу. Для завантаження звіту CSV надсилається той самий
список методом `POST /api/cv-statistics/csv/`, а JSON-файлу — на
`POST /api/cv-statistics/json/`. На сайті кнопки експорту обох форматів доступні
після обчислення статистики.

Для озвучення встановлюється eSpeak NG та за потреби вказується шлях до виконуваного
файлу перед запуском API:

```powershell
winget install --id eSpeak-NG.eSpeak-NG --exact
$env:ESPEAK_NG_PATH = "C:\Program Files\eSpeak NG\espeak-ng.exe"
```

`POST /api/pronunciation/audio/` із тілом `{"word": "beautiful"}` повертає
WAV-файл. Ядро перетворює фонеми ARPAbet зі словника вимови на фонемну
нотацію eSpeak NG; вимова синтезується рушієм і може відрізнятися від IPA
в окремих алофонних деталях. На сайті аудіо можна створити кнопкою
«Прослухати вимову» під результатом аналізу або кнопкою відтворення на
картці кожного складу.

Запуск API і сайту у двох терміналах:

```powershell
cd backend
..\core\.venv\Scripts\python.exe manage.py runserver 8000
```

```powershell
cd frontend
npm run dev
```

Сайт передає `/api` запити локальному Django API та показує попередній поділ
на склади разом із CV-шаблонами.
