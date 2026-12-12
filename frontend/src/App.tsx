import { useEffect, useState, type ChangeEvent, type FormEvent } from 'react'
import { apiUrl } from './api'
import './App.css'

const MAX_WORDS_PER_ANALYSIS = 50

type PronunciationResult = {
  word: string
  ipa: string
  pronunciation_source: 'dictionary' | 'g2p'
  syllabified_ipa: string
  syllables: {
    ipa: string
    cv_pattern: string
  }[]
  alternatives: {
    probability: number
    syllabified_ipa: string
    syllables: {
      ipa: string
      cv_pattern: string
    }[]
  }[]
}

type CVStatisticsReport = {
  words: PronunciationResult[]
  syllable_sequence: string[]
  total_syllables: number
  frequencies: {
    pattern: string
    count: number
    positions: number[]
    intervals: number[]
  }[]
}

type HistoryItem = {
  word: string
  ipa: string
  syllabified_ipa: string
  pronunciation_source: 'dictionary' | 'g2p'
  cv_sequence: string[]
  created_at: string
}

function splitWordList(value: string): string[] {
  return value
    .split(/[\s,;]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function formatAlternativeProbability(probability: number): string {
  const percentage = probability * 100
  if (percentage > 0 && percentage < 0.5) {
    return '<1%'
  }
  return `${Math.round(percentage)}%`
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isPronunciationResult(value: unknown): value is PronunciationResult {
  return (
    isRecord(value) &&
    typeof value.word === 'string' &&
    typeof value.ipa === 'string' &&
    (value.pronunciation_source === 'dictionary' ||
      value.pronunciation_source === 'g2p') &&
    typeof value.syllabified_ipa === 'string' &&
    Array.isArray(value.syllables) &&
    value.syllables.every(
      (syllable) =>
        isRecord(syllable) &&
        typeof syllable.ipa === 'string' &&
        typeof syllable.cv_pattern === 'string',
    ) &&
    Array.isArray(value.alternatives) &&
    value.alternatives.every(
      (alternative) =>
        isRecord(alternative) &&
        typeof alternative.probability === 'number' &&
        typeof alternative.syllabified_ipa === 'string' &&
        Array.isArray(alternative.syllables) &&
        alternative.syllables.every(
          (syllable) =>
            isRecord(syllable) &&
            typeof syllable.ipa === 'string' &&
            typeof syllable.cv_pattern === 'string',
        ),
    )
  )
}

function isCVStatisticsReport(value: unknown): value is CVStatisticsReport {
  return (
    isRecord(value) &&
    Array.isArray(value.words) &&
    value.words.every(isPronunciationResult) &&
    Array.isArray(value.syllable_sequence) &&
    value.syllable_sequence.every((pattern) => typeof pattern === 'string') &&
    typeof value.total_syllables === 'number' &&
    Array.isArray(value.frequencies) &&
    value.frequencies.every(
      (frequency) =>
        isRecord(frequency) &&
        typeof frequency.pattern === 'string' &&
        typeof frequency.count === 'number' &&
        Array.isArray(frequency.positions) &&
        frequency.positions.every((position) => typeof position === 'number') &&
        Array.isArray(frequency.intervals) &&
        frequency.intervals.every((interval) => typeof interval === 'number'),
    )
  )
}

const features = [
  {
    number: '01',
    title: 'Вимова, а не написання',
    description:
      'Майбутній аналіз спиратиметься на фонетичну транскрипцію англійського слова.',
    icon: '音',
  },
  {
    number: '02',
    title: 'Кілька можливих поділів',
    description:
      'Показуватимемо альтернативи та ймовірність кожного варіанта.',
    icon: '↗',
  },
  {
    number: '03',
    title: 'Структура кожного складу',
    description:
      'Побачите послідовність приголосних і голосних у CV-форматі.',
    icon: 'C·V',
  },
]

function App() {
  const [word, setWord] = useState('')
  const [result, setResult] = useState<PronunciationResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const [audioLabel, setAudioLabel] = useState<string | null>(null)
  const [audioError, setAudioError] = useState<string | null>(null)
  const [isAudioLoading, setIsAudioLoading] = useState(false)
  const [wordList, setWordList] = useState('')
  const [fileImportError, setFileImportError] = useState<string | null>(null)
  const [statistics, setStatistics] = useState<CVStatisticsReport | null>(null)
  const [statisticsError, setStatisticsError] = useState<string | null>(null)
  const [isStatisticsLoading, setIsStatisticsLoading] = useState(false)
  const [csvExportError, setCsvExportError] = useState<string | null>(null)
  const [isCsvExporting, setIsCsvExporting] = useState(false)
  const [jsonExportError, setJsonExportError] = useState<string | null>(null)
  const [isJsonExporting, setIsJsonExporting] = useState(false)
  const [history, setHistory] = useState<HistoryItem[]>([])
  const [historyError, setHistoryError] = useState<string | null>(null)
  const [isHistoryLoading, setIsHistoryLoading] = useState(false)
  const maxPatternFrequency = statistics
    ? Math.max(...statistics.frequencies.map((item) => item.count))
    : 0

  useEffect(() => {
    if (!audioUrl) {
      return
    }

    return () => URL.revokeObjectURL(audioUrl)
  }, [audioUrl])

  useEffect(() => {
    void loadHistory()
  }, [])

  async function loadHistory() {
    setHistoryError(null)
    setIsHistoryLoading(true)
    try {
      const response = await fetch(await apiUrl('/api/history/'))
      const payload: unknown = await response.json()
      if (
        !response.ok ||
        typeof payload !== 'object' ||
        payload === null ||
        !('history' in payload) ||
        !Array.isArray(payload.history)
      ) {
        throw new Error('Не вдалося завантажити історію.')
      }

      const items = payload.history.filter(
        (item): item is HistoryItem =>
          typeof item === 'object' &&
          item !== null &&
          'word' in item &&
          typeof item.word === 'string' &&
          'ipa' in item &&
          typeof item.ipa === 'string' &&
          'pronunciation_source' in item &&
          (item.pronunciation_source === 'dictionary' ||
            item.pronunciation_source === 'g2p') &&
          'syllabified_ipa' in item &&
          typeof item.syllabified_ipa === 'string' &&
          'cv_sequence' in item &&
          Array.isArray(item.cv_sequence) &&
          item.cv_sequence.every(
            (pattern: unknown) => typeof pattern === 'string',
          ) &&
          'created_at' in item &&
          typeof item.created_at === 'string',
      )
      setHistory(items)
    } catch (caughtError) {
      setHistoryError(
        caughtError instanceof Error
          ? caughtError.message
          : 'Не вдалося завантажити історію.',
      )
    } finally {
      setIsHistoryLoading(false)
    }
  }

  async function clearHistory() {
    setHistoryError(null)
    try {
      const response = await fetch(await apiUrl('/api/history/'), {
        method: 'DELETE',
      })
      if (!response.ok) {
        throw new Error('Не вдалося очистити історію.')
      }
      setHistory([])
    } catch (caughtError) {
      setHistoryError(
        caughtError instanceof Error
          ? caughtError.message
          : 'Не вдалося очистити історію.',
      )
    }
  }

  async function handleAnalyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setResult(null)
    setError(null)
    setAudioUrl(null)
    setAudioLabel(null)
    setAudioError(null)
    setIsLoading(true)

    try {
      const response = await fetch(await apiUrl('/api/pronunciation/'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ word }),
      })
      const payload: unknown = await response.json()

      if (!response.ok) {
        const detail =
          typeof payload === 'object' &&
          payload !== null &&
          'detail' in payload &&
          typeof payload.detail === 'string'
            ? payload.detail
            : 'Не вдалося отримати вимову. Спробуй ще раз.'
        throw new Error(detail)
      }

      if (
        typeof payload !== 'object' ||
        payload === null ||
        !('word' in payload) ||
        typeof payload.word !== 'string' ||
        !('ipa' in payload) ||
        typeof payload.ipa !== 'string' ||
        !('pronunciation_source' in payload) ||
        (payload.pronunciation_source !== 'dictionary' &&
          payload.pronunciation_source !== 'g2p') ||
        !('syllabified_ipa' in payload) ||
        typeof payload.syllabified_ipa !== 'string' ||
        !('syllables' in payload) ||
        !Array.isArray(payload.syllables) ||
        !payload.syllables.every(
          (syllable) =>
            typeof syllable === 'object' &&
            syllable !== null &&
            'ipa' in syllable &&
            typeof syllable.ipa === 'string' &&
            'cv_pattern' in syllable &&
            typeof syllable.cv_pattern === 'string',
        ) ||
        !('alternatives' in payload) ||
        !Array.isArray(payload.alternatives) ||
        !payload.alternatives.every(
          (alternative) =>
            typeof alternative === 'object' &&
            alternative !== null &&
            'probability' in alternative &&
            typeof alternative.probability === 'number' &&
            'syllabified_ipa' in alternative &&
            typeof alternative.syllabified_ipa === 'string' &&
            'syllables' in alternative &&
            Array.isArray(alternative.syllables) &&
            alternative.syllables.every(
              (syllable: unknown) =>
                typeof syllable === 'object' &&
                syllable !== null &&
                'ipa' in syllable &&
                typeof syllable.ipa === 'string' &&
                'cv_pattern' in syllable &&
                typeof syllable.cv_pattern === 'string',
            ),
        )
      ) {
        throw new Error('Сервер повернув некоректну відповідь.')
      }

      setResult({
        word: payload.word,
        ipa: payload.ipa,
        pronunciation_source: payload.pronunciation_source,
        syllabified_ipa: payload.syllabified_ipa,
        syllables: payload.syllables,
        alternatives: payload.alternatives,
      })
      await loadHistory()
    } catch (caughtError) {
      setError(
        caughtError instanceof TypeError
          ? 'Не вдалося з’єднатися із сервером. Перевір, чи запущений API.'
          : caughtError instanceof SyntaxError
            ? 'Сервер повернув некоректну відповідь.'
            : caughtError instanceof Error
              ? caughtError.message
              : 'Сталася невідома помилка. Спробуй ще раз.',
      )
    } finally {
      setIsLoading(false)
    }
  }

  async function handlePlayPronunciation(
    syllableIndex?: number,
    alternativeIndex?: number,
  ) {
    if (!result) {
      return
    }

    setAudioUrl(null)
    setAudioLabel(null)
    setAudioError(null)
    setIsAudioLoading(true)

    try {
      const audioRequest: {
        word: string
        syllable_index?: number
        alternative_index?: number
      } = { word: result.word }
      if (syllableIndex !== undefined) {
        audioRequest.syllable_index = syllableIndex
      }
      if (alternativeIndex !== undefined) {
        audioRequest.alternative_index = alternativeIndex
      }

      const response = await fetch(await apiUrl('/api/pronunciation/audio/'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(audioRequest),
      })

      if (!response.ok) {
        const payload: unknown = await response.json()
        const detail =
          typeof payload === 'object' &&
          payload !== null &&
          'detail' in payload &&
          typeof payload.detail === 'string'
            ? payload.detail
            : 'Не вдалося створити аудіо. Спробуй ще раз.'
        throw new Error(detail)
      }

      const audioBlob = await response.blob()
      setAudioUrl(URL.createObjectURL(audioBlob))
      setAudioLabel(
        alternativeIndex !== undefined
          ? `Варіант ${alternativeIndex} з паузами`
          : syllableIndex === undefined
            ? `Слово ${result.word}`
            : `Склад ${syllableIndex}`,
      )
    } catch (caughtError) {
      setAudioError(
        caughtError instanceof TypeError
          ? 'Не вдалося з’єднатися із сервером. Перевір, чи запущений API.'
          : caughtError instanceof SyntaxError
            ? 'Сервер повернув некоректну відповідь.'
            : caughtError instanceof Error
              ? caughtError.message
              : 'Не вдалося створити аудіо. Спробуй ще раз.',
      )
    } finally {
      setIsAudioLoading(false)
    }
  }

  async function handleImportWordList(event: ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget
    const file = input.files?.[0]
    input.value = ''
    setFileImportError(null)

    if (!file) {
      return
    }

    if (!file.name.toLowerCase().endsWith('.txt')) {
      setFileImportError('Обери звичайний текстовий файл із розширенням .txt.')
      return
    }

    try {
      const words = splitWordList(await file.text())

      if (words.length === 0) {
        setFileImportError('У файлі не знайдено слів.')
        return
      }
      if (words.length > MAX_WORDS_PER_ANALYSIS) {
        setFileImportError(
          `Можна імпортувати не більше ніж ${MAX_WORDS_PER_ANALYSIS} слів.`,
        )
        return
      }
      if (words.some((item) => !/^[a-z]+$/i.test(item))) {
        setFileImportError(
          'Файл має містити лише англійські слова літерами A-Z.',
        )
        return
      }
      if (words.some((item) => item.length > 100)) {
        setFileImportError('Довжина кожного слова не може перевищувати 100 літер.')
        return
      }

      setWordList(words.join(', '))
      setStatistics(null)
      setStatisticsError(null)
    } catch (caughtError) {
      setFileImportError(
        caughtError instanceof Error
          ? `Не вдалося прочитати файл: ${caughtError.message}`
          : 'Не вдалося прочитати файл.',
      )
    }
  }

  async function handleAnalyzeWordList(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setStatistics(null)
    setStatisticsError(null)
    const words = splitWordList(wordList)

    if (words.length === 0) {
      setStatisticsError('Введи хоча б одне англійське слово.')
      return
    }
    if (words.length > MAX_WORDS_PER_ANALYSIS) {
      setStatisticsError(
        `Можна аналізувати не більше ніж ${MAX_WORDS_PER_ANALYSIS} слів за раз.`,
      )
      return
    }

    setIsStatisticsLoading(true)
    try {
      const response = await fetch(await apiUrl('/api/cv-statistics/'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ words }),
      })
      const payload: unknown = await response.json()

      if (!response.ok) {
        const detail =
          isRecord(payload) && typeof payload.detail === 'string'
            ? payload.detail
            : isRecord(payload) &&
                Array.isArray(payload.words) &&
                typeof payload.words[0] === 'string'
              ? payload.words[0]
              : 'Не вдалося побудувати звіт. Перевір список слів.'
        throw new Error(detail)
      }

      if (!isCVStatisticsReport(payload)) {
        throw new Error('Сервер повернув некоректний звіт.')
      }

      setStatistics(payload)
    } catch (caughtError) {
      setStatisticsError(
        caughtError instanceof TypeError
          ? 'Не вдалося з’єднатися із сервером. Перевір, чи запущений API.'
          : caughtError instanceof SyntaxError
            ? 'Сервер повернув некоректну відповідь.'
            : caughtError instanceof Error
              ? caughtError.message
              : 'Сталася невідома помилка. Спробуй ще раз.',
      )
    } finally {
      setIsStatisticsLoading(false)
    }
  }

  async function handleDownloadCsv(report: CVStatisticsReport) {
    setCsvExportError(null)
    setIsCsvExporting(true)

    try {
      const response = await fetch(await apiUrl('/api/cv-statistics/csv/'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          words: report.words.map((item) => item.word),
        }),
      })

      if (!response.ok) {
        const payload: unknown = await response.json()
        const detail =
          isRecord(payload) && typeof payload.detail === 'string'
            ? payload.detail
            : 'Не вдалося створити CSV-файл.'
        throw new Error(detail)
      }

      if (!response.headers.get('content-type')?.includes('text/csv')) {
        throw new Error('Сервер повернув файл у невідомому форматі.')
      }

      const file = await response.blob()
      const url = URL.createObjectURL(file)
      const link = document.createElement('a')
      link.href = url
      link.download = 'syllabify-cv-statistics.csv'
      document.body.append(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 0)
    } catch (caughtError) {
      setCsvExportError(
        caughtError instanceof TypeError
          ? 'Не вдалося з’єднатися із сервером. Перевір, чи запущений API.'
          : caughtError instanceof SyntaxError
            ? 'Сервер повернув некоректну відповідь.'
            : caughtError instanceof Error
              ? caughtError.message
              : 'Не вдалося створити CSV-файл.',
      )
    } finally {
      setIsCsvExporting(false)
    }
  }

  async function handleDownloadJson(report: CVStatisticsReport) {
    setJsonExportError(null)
    setIsJsonExporting(true)

    try {
      const response = await fetch(await apiUrl('/api/cv-statistics/json/'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          words: report.words.map((item) => item.word),
        }),
      })

      if (!response.ok) {
        const payload: unknown = await response.json()
        const detail =
          isRecord(payload) && typeof payload.detail === 'string'
            ? payload.detail
            : 'Не вдалося створити JSON-файл.'
        throw new Error(detail)
      }

      if (!response.headers.get('content-type')?.includes('application/json')) {
        throw new Error('Сервер повернув файл у невідомому форматі.')
      }

      const file = await response.blob()
      const url = URL.createObjectURL(file)
      const link = document.createElement('a')
      link.href = url
      link.download = 'syllabify-cv-statistics.json'
      document.body.append(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 0)
    } catch (caughtError) {
      setJsonExportError(
        caughtError instanceof TypeError
          ? 'Не вдалося з’єднатися із сервером. Перевір, чи запущений API.'
          : caughtError instanceof SyntaxError
            ? 'Сервер повернув некоректну відповідь.'
            : caughtError instanceof Error
              ? caughtError.message
              : 'Не вдалося створити JSON-файл.',
      )
    } finally {
      setIsJsonExporting(false)
    }
  }

  return (
    <main>
      <header className="site-header">
        <a className="brand" href="#top" aria-label="Syllabify — на головну">
          <span className="brand-mark" aria-hidden="true">
            sy
          </span>
          <span className="brand-name">syllabify</span>
        </a>

        <nav className="main-nav" aria-label="Головна навігація">
          <a href="#features">Можливості</a>
          <a href="#workflow">Як це працює</a>
        </nav>

        <a className="header-link" href="#analyzer">
          До інструмента <span aria-hidden="true">↗</span>
        </a>
      </header>

      <section className="hero section-wrap" id="top">
        <div className="hero-copy">
          <p className="eyebrow">
            <span className="status-dot" />
            Лабораторія англійської фонетики
          </p>
          <h1>
            Відкрий
            <br />
            <span>ритм</span> слова.
          </h1>
          <p className="hero-description">
            Досліджуй, як англійські слова звучать і діляться на склади.
            Зрозуміла фонетика — крок ближче до впевненої вимови.
          </p>
          <a className="button button-dark" href="#analyzer">
            Переглянути інструмент <span aria-hidden="true">↓</span>
          </a>
          <p className="hero-note">Освітній проєкт про силуабіфікацію</p>
        </div>

        <div className="sample-card" aria-label="Приклад фонетичного поділу">
          <div className="sample-card-top">
            <span className="sample-label">Приклад поділу</span>
            <span className="sample-spark" aria-hidden="true">
              ✳
            </span>
          </div>
          <p className="sample-word">beautiful</p>
          <p className="sample-ipa">/ˈbjuː.tɪ.fəl/</p>
          <div className="syllables" aria-label="beautiful: beau · ti · ful">
            <span>beau</span>
            <i aria-hidden="true" />
            <span>ti</span>
            <i aria-hidden="true" />
            <span>ful</span>
          </div>
          <div className="sample-card-bottom">
            <span>3 склади</span>
            <span className="sample-pattern">
              CCV <b>·</b> CV <b>·</b> CVC
            </span>
          </div>
          <span className="card-decoration" aria-hidden="true">
            syllable
          </span>
        </div>

        <span className="hero-index" aria-hidden="true">
          01 / 03
        </span>
      </section>

      <section className="analyzer-section" id="analyzer">
        <div className="section-wrap analyzer-layout">
          <div className="analyzer-heading">
            <p className="eyebrow">Твій робочий простір</p>
            <h2>
              Слова на частини.
              <br />
              <span>Зміст — на поверхню.</span>
            </h2>
            <p>
              Введи англійське слово, щоб побачити транскрипцію IPA,
              попередній поділ на склади та їхні CV-шаблони.
            </p>
          </div>
          <div className="analyzer-preview">
            <div className="preview-heading">
              <span className="preview-icon" aria-hidden="true">
                ✳
              </span>
              <div>
                <strong>Аналіз слова</strong>
                <span>Англійська · IPA</span>
              </div>
              <span className="coming-soon">Правила · прототип</span>
            </div>
            <form onSubmit={handleAnalyze}>
              <label className="input-label" htmlFor="word-input">
                Введи одне англійське слово
              </label>
              <div className="input-row">
                <input
                  id="word-input"
                  type="text"
                  placeholder="Наприклад, wonderful"
                  value={word}
                  onChange={(event) => setWord(event.target.value)}
                  autoComplete="off"
                  required
                />
                <button type="submit" disabled={isLoading || isAudioLoading}>
                  {isLoading ? 'Шукаємо…' : 'Показати IPA'}{' '}
                  <span aria-hidden="true">→</span>
                </button>
              </div>
            </form>
            {error && (
              <p className="analyzer-message analyzer-error" role="alert">
                {error}
              </p>
            )}
            {result && (
              <div className="pronunciation-result" aria-live="polite">
                <span className="result-label">
                  Попередній поділ слова {result.word}
                </span>
                <strong>/{result.syllabified_ipa}/</strong>
                <span className="result-original">
                  Суцільна IPA-транскрипція: /{result.ipa}/
                </span>
                {result.pronunciation_source === 'g2p' && (
                  <span className="pronunciation-estimate" role="status">
                    Словника не знайшлося: вимову оцінено локально через eSpeak
                    NG. Перевір результат — вимова й поділ можуть бути
                    неточними.
                  </span>
                )}
                <div className="result-syllables">
                  {result.syllables.map((syllable, index) => (
                    <div
                      className="syllable-chip"
                      key={`${index}-${syllable.ipa}`}
                    >
                      <b>{syllable.ipa}</b>
                      <small>{syllable.cv_pattern}</small>
                      <button
                        className="syllable-audio-button"
                        type="button"
                        aria-label={`Прослухати склад ${index + 1}`}
                        onClick={() => handlePlayPronunciation(index + 1)}
                        disabled={isAudioLoading}
                      >
                        ▶
                      </button>
                    </div>
                  ))}
                </div>
                <span className="result-note">
                  Попередня евристика за вимовним словником і правилом
                  максимального початку; поділ може бути неоднозначним.
                </span>
                {result.alternatives.length > 1 && (
                  <div className="alternative-results">
                    <span className="result-label">Варіанти поділу</span>
                    <span className="result-note">
                      Орієнтовний рейтинг прототипу CRF; відсотки нормовані
                      лише серед показаних варіантів. Кнопка ▶ додає короткі
                      паузи між складами.
                    </span>
                    {result.alternatives.map((alternative, index) => (
                      <div
                        className="alternative-result"
                        key={`${alternative.syllabified_ipa}-${index}`}
                      >
                        <strong>/{alternative.syllabified_ipa}/</strong>
                        <span>
                          {formatAlternativeProbability(alternative.probability)}
                        </span>
                        <div className="alternative-syllables">
                          {alternative.syllables.map((syllable, syllableIndex) => (
                            <span
                              className="alternative-syllable"
                              key={`${syllableIndex}-${syllable.ipa}`}
                            >
                              {syllable.ipa} <small>{syllable.cv_pattern}</small>
                            </span>
                          ))}
                        </div>
                        <button
                          className="alternative-audio-button"
                          type="button"
                          aria-label={`Прослухати варіант ${index + 1} з паузами між складами`}
                          onClick={() =>
                            handlePlayPronunciation(undefined, index + 1)
                          }
                          disabled={isAudioLoading}
                        >
                          ▶
                        </button>
                      </div>
                    ))}
                  </div>
                )}
                <button
                  className="audio-button"
                  type="button"
                  onClick={() => handlePlayPronunciation()}
                  disabled={isAudioLoading}
                >
                  {isAudioLoading ? 'Створюємо аудіо…' : 'Прослухати вимову'}
                </button>
                {audioError && (
                  <p className="analyzer-message analyzer-error" role="alert">
                    {audioError}
                  </p>
                )}
                {audioUrl && (
                  <>
                    <span className="audio-label">
                      Озвучення: {audioLabel}
                    </span>
                    <audio
                      className="pronunciation-audio"
                      controls
                      preload="metadata"
                      src={audioUrl}
                    >
                      Браузер не підтримує відтворення аудіо.
                    </audio>
                  </>
                )}
                <div className="history-block">
                  <div className="history-heading">
                    <span className="result-label">Історія аналізів</span>
                    {history.length > 0 && (
                      <button
                        type="button"
                        className="history-clear"
                        onClick={clearHistory}
                      >
                        Очистити
                      </button>
                    )}
                  </div>
                  {historyError && (
                    <p className="analyzer-message analyzer-error" role="alert">
                      {historyError}
                    </p>
                  )}
                  {isHistoryLoading ? (
                    <p className="history-empty">Завантаження…</p>
                  ) : history.length === 0 ? (
                    <p className="history-empty">Ще немає збережених аналізів.</p>
                  ) : (
                    <div className="history-list">
                      {history.map((item) => (
                        <button
                          type="button"
                          className="history-item"
                          key={`${item.word}-${item.created_at}`}
                          onClick={() => setWord(item.word)}
                        >
                          <strong>{item.word}</strong>
                          <span>/{item.syllabified_ipa}/</span>
                          <small>{item.cv_sequence.join(' · ')}</small>
                          {item.pronunciation_source === 'g2p' && (
                            <span className="history-estimate">
                              приблизна вимова
                            </span>
                          )}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
            {!error && !result && (
              <p className="preview-hint" aria-live="polite">
                {isLoading
                  ? 'Звертаємося до словника вимови…'
                  : 'Після аналізу з’являться транскрипція та попередній поділ на склади.'}
              </p>
            )}
          </div>
        </div>
        <section className="section-wrap statistics-panel" aria-labelledby="statistics-title">
          <div className="statistics-intro">
            <p className="eyebrow">Аналіз послідовності</p>
            <h3 id="statistics-title">Де повторюються склади?</h3>
            <p>
              Введи до 50 слів, розділяючи їх пробілами, комами або крапками з
              комою. Побудуємо CV-послідовність і відстані між повторами
              шаблонів.
            </p>
          </div>
          <div className="statistics-content">
            <form onSubmit={handleAnalyzeWordList}>
              <label className="input-label" htmlFor="word-list-input">
                Список англійських слів
              </label>
              <textarea
                id="word-list-input"
                rows={3}
                placeholder="Наприклад: beautiful, computer, family"
                value={wordList}
                onChange={(event) => {
                  setWordList(event.target.value)
                  setFileImportError(null)
                }}
                required
              />
              <input
                className="word-list-file-input"
                id="word-list-file"
                type="file"
                accept=".txt,text/plain"
                aria-label="Імпортувати список англійських слів із TXT-файлу"
                onChange={handleImportWordList}
              />
              <p className="word-list-file-help">
                TXT-файл: слова через пробіли, коми або крапки з комою; до 50
                слів.
              </p>
              {fileImportError && (
                <p className="analyzer-message analyzer-error" role="alert">
                  {fileImportError}
                </p>
              )}
              <button
                className="statistics-submit"
                type="submit"
                disabled={isStatisticsLoading}
              >
                {isStatisticsLoading ? 'Обчислюємо…' : 'Побудувати звіт'}
                <span aria-hidden="true">→</span>
              </button>
            </form>
            {statisticsError && (
              <p className="analyzer-message analyzer-error" role="alert">
                {statisticsError}
              </p>
            )}
            {statistics && (
              <div className="statistics-result" aria-live="polite">
                <div className="statistics-summary">
                  <strong>{statistics.words.length} слів</strong>
                  <span>{statistics.total_syllables} складів у вибірці</span>
                  <div className="statistics-export-actions">
                    <button
                      className="download-report-button"
                      type="button"
                      onClick={() => handleDownloadJson(statistics)}
                      disabled={isJsonExporting}
                    >
                      {isJsonExporting ? 'Готуємо JSON…' : 'Завантажити JSON'}
                    </button>
                    <button
                      className="download-report-button"
                      type="button"
                      onClick={() => handleDownloadCsv(statistics)}
                      disabled={isCsvExporting}
                    >
                      {isCsvExporting ? 'Готуємо CSV…' : 'Завантажити CSV'}
                    </button>
                  </div>
                </div>
                {statistics.words.some(
                  (item) => item.pronunciation_source === 'g2p',
                ) && (
                  <p className="pronunciation-estimate" role="status">
                    Для частини слів вимову оцінено через eSpeak NG, бо їх не
                    було у словнику. Відповідні CV-шаблони можуть бути неточними.
                  </p>
                )}
                <p className="statistics-label">Послідовність CV-шаблонів</p>
                <div className="pattern-sequence">
                  {statistics.syllable_sequence.map((pattern, index) => (
                    <span
                      className="sequence-chip"
                      key={`${index}-${pattern}`}
                      title={`Склад ${index + 1}`}
                    >
                      {pattern}
                    </span>
                  ))}
                </div>
                <p className="statistics-label">Частота CV-шаблонів</p>
                <div
                  className="pattern-frequency-chart"
                  role="list"
                  aria-label="Частота CV-шаблонів у вибірці"
                >
                  {statistics.frequencies.map((frequency) => (
                    <div
                      className="pattern-frequency-row"
                      key={frequency.pattern}
                      role="listitem"
                    >
                      <span className="pattern-frequency-label">
                        {frequency.pattern}
                      </span>
                      <div
                        className="pattern-frequency-track"
                        role="progressbar"
                        aria-label={`Частота шаблону ${frequency.pattern}`}
                        aria-valuemin={0}
                        aria-valuemax={maxPatternFrequency}
                        aria-valuenow={frequency.count}
                      >
                        <div
                          className="pattern-frequency-bar"
                          style={{
                            width: `${(frequency.count / maxPatternFrequency) * 100}%`,
                          }}
                        />
                      </div>
                      <span className="pattern-frequency-count">
                        {frequency.count}
                      </span>
                    </div>
                  ))}
                </div>
                <p className="statistics-label">Частоти та відстані</p>
                <div className="statistics-table-wrap">
                  <table className="statistics-table">
                    <thead>
                      <tr>
                        <th scope="col">Шаблон</th>
                        <th scope="col">Кількість</th>
                        <th scope="col">Позиції складів</th>
                        <th scope="col">Інтервали</th>
                      </tr>
                    </thead>
                    <tbody>
                      {statistics.frequencies.map((frequency) => (
                        <tr key={frequency.pattern}>
                          <th scope="row">{frequency.pattern}</th>
                          <td>{frequency.count}</td>
                          <td>{frequency.positions.join(', ')}</td>
                          <td>
                            {frequency.intervals.length
                              ? frequency.intervals.join(', ')
                              : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="result-note">
                  Позиції та інтервали рахуються у складах усієї послідовності.
                </p>
                {csvExportError && (
                  <p className="analyzer-message analyzer-error" role="alert">
                    {csvExportError}
                  </p>
                )}
                {jsonExportError && (
                  <p className="analyzer-message analyzer-error" role="alert">
                    {jsonExportError}
                  </p>
                )}
              </div>
            )}
          </div>
        </section>
      </section>

      <section className="features-section section-wrap" id="features">
        <div className="section-heading">
          <p className="eyebrow">Що досліджуватимемо</p>
          <h2>
            Не просто поділ.
            <br />
            <span>Цілий звуковий ландшафт.</span>
          </h2>
        </div>
        <div className="feature-grid">
          {features.map((feature) => (
            <article className="feature-card" key={feature.number}>
              <div className="feature-card-top">
                <span className="feature-icon" aria-hidden="true">
                  {feature.icon}
                </span>
                <span className="feature-number">{feature.number}</span>
              </div>
              <h3>{feature.title}</h3>
              <p>{feature.description}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="workflow-section" id="workflow">
        <div className="section-wrap workflow-content">
          <p className="eyebrow">Задум проєкту</p>
          <div className="workflow-row">
            <h2>Від написання<br />до звучання.</h2>
            <p>
              Syllabify — проєкт для автоматичної силабіфікації
              англійських слів. Починаємо з вебсайту, де можна подивитися транскрипцію та попередній поділ на склади.
              У майбутньому додаватимемо інструменти фонетичного аналізу.
            </p>
            <span className="workflow-mark" aria-hidden="true">
              sy.
            </span>
          </div>
        </div>
      </section>

      <footer className="site-footer section-wrap">
        <a className="brand footer-brand" href="#top">
          <span className="brand-mark" aria-hidden="true">
            sy
          </span>
          <span className="brand-name">syllabify</span>
        </a>
        <p>Англійська мова, складена по складах.</p>
        <a className="back-to-top" href="#top">
          На початок ↑
        </a>
      </footer>
    </main>
  )
}

export default App
