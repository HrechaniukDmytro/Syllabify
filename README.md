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

## Публічний веб-деплой (Render)

У корені проєкту є Dockerfile для збирання React-фронтенду та Django API в
одному контейнері. Для локальної перевірки з установленим Docker:

```powershell
docker build -t syllabify-web .
docker run --rm -p 8000:8000 -e SECRET_KEY=local-test-key -e "ALLOWED_HOSTS=localhost,127.0.0.1" syllabify-web
```

Відкрий `http://localhost:8000`. Контейнер запускає міграції перед Gunicorn,
а WhiteNoise обслуговує фронтенд та його асети. API залишається доступним за
`/api/`; невідомі вебмаршрути повертають SPA `index.html`.

Для Render створи **New > Blueprint**, під'єднай GitHub-репозиторій і вибери
`render.yaml`. Blueprint створює Free Web Service, генерує `SECRET_KEY` і
налаштовує `DEBUG` та `ALLOWED_HOSTS`. Render сам передає порт через `PORT`.
Ті самі змінні можна задати вручну: `SECRET_KEY`, `DEBUG`,
`ALLOWED_HOSTS` (список хостів через кому). Для локального API також
підтримуються старі `DJANGO_SECRET_KEY` і `DJANGO_DEBUG`.

На Render Free локальна SQLite-база з історією зберігається на тимчасовому
диску контейнера й може очищатися під час перезапуску або нового деплою.
Для постійного збереження історії потрібне зовнішнє сховище, наприклад
PostgreSQL.

## Десктопна оболонка (Tauri 2)

Для розробки потрібні Rust, Microsoft C++ Build Tools і WebView2 Runtime.
Перед першим запуском встанови Python-залежності, описані нижче, та виконай:

```powershell
cd frontend
npm install
npm run tauri:dev
```

Команда збирає Python API у sidecar, запускає його на локальному loopback-порті
та відкриває desktop-застосунок. SQLite-база desktop-застосунку зберігається у
папці даних користувача. Для запуску лише вебсайту API, як і раніше, треба
запускати окремо.

GitHub Actions перевіряє тести ядра й API та збирає desktop-застосунок із
sidecar на Windows, Linux і macOS. Ручний запуск workflow у GitHub Actions і
далі створює інсталятори як тимчасові артефакти на 14 днів.
Після перевірок workflow збере MSI для Windows, DEB та AppImage для Linux і
DMG для macOS та прикріпить їх до GitHub Release. Звичайні push у гілки й далі
запускають перевірки, не створюючи релізу. Інсталятори можна завантажити зі
сторінки [GitHub Releases](https://github.com/HrechaniukDmytro/Syllabify/releases).

## Обчислювальне ядро та API

Потрібен Python 3.11 або новіший.

```powershell
cd core
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test,desktop]"
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m pip install -r ..\backend\requirements.txt
```

Ядро перетворює англійські слова у IPA та формує попередній поділ на склади
з CV-шаблонами за фонемами CMU та правилом максимального початку. Для ранжування
альтернативних варіантів додано прототип лінійного CRF на вбудованому корпусі
з 500 силабіфікованих записів CMUdict. Ознаки моделі враховують контекст фонем,
наголос, зміну сонорності та межі, запропоновані MOP; відсотки альтернатив
нормовані серед показаних гіпотез і не є каліброваною впевненістю. Для
відтворюваного порівняння CRF з базовим MOP виконується leave-one-out оцінювання:

```powershell
cd core
.\.venv\Scripts\python.exe scripts\evaluate_crf.py
```

Щоб оцінити власний розмічений корпус, створи CSV у форматі:

```csv
word,arpabet_syllables
beautiful,"B Y UW1 | T AH0 | F AH0 L"
secret,"S IY1 | K R IH0 T"
```

Фонеми вказуються у форматі ARPAbet CMU, пробіл розділяє фонеми, а `|`
розділяє склади. Кожне слово та послідовність фонем перевіряються проти
словника CMU перед оцінюванням. Той самий корпус можна використовувати для
навчання CRF у веб-API, задавши шлях перед запуском сервера:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_crf.py --corpus .\my-syllables.csv
$env:SYLLABIFY_CRF_CORPUS = (Resolve-Path .\my-syllables.csv).Path
```

Для демонстрації активного еталонного корпусу експортуй його у CSV:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_crf.py --export-corpus .\reference-corpus.csv
.\.venv\Scripts\python.exe scripts\evaluate_crf.py --corpus .\my-syllables.csv --export-corpus .\validated-corpus.csv
```

Без цієї змінної використовується вбудований навчальний корпус. Після зміни
CSV перезапустіть API, щоб модель навчилася на оновлених даних. Некоректний
налаштований корпус повертає помилку конфігурації, а не непомітно перемикається
на вбудовані дані.

Скрипт виконує leave-one-out оцінювання та друкує порівняльні метрики MOP і CRF:
word-level exact match, precision/recall/F1 для меж фонем та цілих сегментів
складів. Також показує Mean Reciprocal Rank (MRR) для еталонного поділу серед
альтернатив, ранжованих CRF, розмір корпусу, кількість еталонних меж і список слів,
де CRF не збігся з еталоном. Precision/recall/F1 обчислюються micro-усередненням
за всіма словами. MRR відображає позицію еталонного поділу серед альтернатив,
ранжованих за оцінкою CRF; набір кандидатів обмежений гіпотезами базової
евристики й не є самостійною перевіркою їх повноти.

Вбудований широкий корпус містить 500 англійських слів із силабіфікованої версії
CMUdict 0.6 (1998). Фонеми кожного запису звірені з вимовним словником, який
використовує проєкт; межі складів взяті з опублікованого джерела. Для порівняння
додано окремий корпус `syllabified_cmudict_frequency_500.csv`: це 500
найчастотніших багатоскладових слів із англійського списку FrequencyWords,
побудованого на OpenSubtitles 2018; розмітка також взята з CMUdict і перевірена
проти вимовного словника проєкту. Джерела, спосіб відбору та умови атрибуції
описані у `core/src/syllabify_core/data/NOTICE.txt` і
`core/src/syllabify_core/data/NOTICE-frequency.txt` та
`core/src/syllabify_core/data/NOTICE-combined.txt`.

Результати leave-one-out оцінювання:

| Корпус | Слів | MOP exact | CRF exact | MOP boundary F1 | CRF boundary F1 | CRF MRR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Широкий | 500 | 87,4% | 91,2% | 93,4% | 94,6% | 89,7% |
| Частотний | 500 | 90,2% | 96,2% | 94,2% | 97,1% | 91,3% |
| Об'єднаний | 980 | 88,7% | 94,2% | 93,7% | 95,9% | 90,4% |

Об'єднаний корпус `syllabified_cmudict_combined_980.csv` містить 980 унікальних
слів після усунення 20 однакових записів. Частотний та об'єднаний корпуси поки
є варіантами для порівняння: активний корпус за замовчуванням лишається широким
набором із 500 слів. Усі наведені метрики оцінюють згоду з CMUdict, а не з
незалежною людською розміткою.

Окреме оцінювання частотного або об'єднаного корпуса:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_crf.py --corpus .\src\syllabify_core\data\syllabified_cmudict_frequency_500.csv
.\.venv\Scripts\python.exe scripts\evaluate_crf.py --corpus .\src\syllabify_core\data\syllabified_cmudict_combined_980.csv
```

Щоб тимчасово навчати API на об'єднаному корпусі, задай змінну середовища
перед його запуском:

```powershell
$env:SYLLABIFY_CRF_CORPUS = (Resolve-Path .\src\syllabify_core\data\syllabified_cmudict_combined_980.csv).Path
```

[Заголовок джерела CMUdict](https://github.com/myshell-ai/MeloTTS/blob/209145371cff8fc3bd60d7be902ea69cbdb7965a/melo/text/cmudict.rep)
дозволяє використання для досліджень і комерції та просить вказувати походження.
Сам CMUdict застерігає, що словник може містити помилки, тому жоден із цих
корпусів не є незалежною перевіркою для всієї англійської мови.

Спершу система використовує вимову з вбудованого словника. Якщо слова там
немає, локальний eSpeak NG оцінює вимову з написання; API повертає
`pronunciation_source: "g2p"`, а сайт позначає такий результат як приблизний.
Це збільшує кількість слів, які можна обробити, але не гарантує правильної
вимови чи меж складів. API `POST /api/pronunciation/` із тілом `{"word": "beautiful"}`
повертає транскрипцію, поділ і CV-шаблони. API `POST /api/cv-statistics/`
приймає список слів (`{"words": ["beautiful", "computer"]}`) та повертає
послідовність CV-шаблонів, їхні частоти, позиції і відстані між повтореннями.
Сайт також візуалізує частоти шаблонів горизонтальною діаграмою.
Один звіт обмежений 50 словами; у вебінтерфейсі список можна імпортувати з
TXT-файлу. Для завантаження звіту CSV надсилається той самий
список методом `POST /api/cv-statistics/csv/`, а JSON-файлу — на
`POST /api/cv-statistics/json/`. На сайті кнопки експорту обох форматів доступні
після обчислення статистики.

Для озвучення та оцінки вимови слів поза словником встановлюється eSpeak NG
і за потреби вказується шлях до виконуваного файлу перед запуском API:

```powershell
winget install --id eSpeak-NG.eSpeak-NG --exact
$env:ESPEAK_NG_PATH = "C:\Program Files\eSpeak NG\espeak-ng.exe"
```

`POST /api/pronunciation/audio/` із тілом `{"word": "beautiful"}` повертає
WAV-файл. Ядро перетворює фонеми ARPAbet зі словника вимови на фонемну
нотацію eSpeak NG; вимова синтезується рушієм і може відрізнятися від IPA
в окремих алофонних деталях. На сайті аудіо можна створити кнопкою
«Прослухати вимову» під результатом аналізу або кнопкою відтворення на
картці кожного складу. Кнопка біля альтернативи додає короткі паузи між її
складами, щоб на слух підкреслити запропоновані межі; це навчальна візуалізація,
а не природна просодія.

Успішні аналізи окремих слів зберігаються у локальній SQLite-базі.
`GET /api/history/` повертає до 20 останніх записів, а `DELETE /api/history/`
очищує історію. На сайті кожен запис можна натиснути для повторного введення
слова у форму аналізу.

Запуск API і сайту у двох терміналах:

```powershell
cd backend
..\core\.venv\Scripts\python.exe manage.py migrate
..\core\.venv\Scripts\python.exe manage.py runserver 8000
```

```powershell
cd frontend
npm run dev
```

Сайт передає `/api` запити локальному Django API та показує попередній поділ
на склади разом із CV-шаблонами.
