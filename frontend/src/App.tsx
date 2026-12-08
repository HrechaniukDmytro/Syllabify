import { useState, type FormEvent } from 'react'
import './App.css'

type PronunciationResult = {
  word: string
  ipa: string
  syllabified_ipa: string
  syllables: {
    ipa: string
    cv_pattern: string
  }[]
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

  async function handleAnalyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setResult(null)
    setError(null)
    setIsLoading(true)

    try {
      const response = await fetch('/api/pronunciation/', {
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
        )
      ) {
        throw new Error('Сервер повернув некоректну відповідь.')
      }

      setResult({
        word: payload.word,
        ipa: payload.ipa,
        syllabified_ipa: payload.syllabified_ipa,
        syllables: payload.syllables,
      })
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
                <button type="submit" disabled={isLoading}>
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
                <div className="result-syllables">
                  {result.syllables.map((syllable, index) => (
                    <span
                      className="syllable-chip"
                      key={`${index}-${syllable.ipa}`}
                    >
                      <b>{syllable.ipa}</b>
                      <small>{syllable.cv_pattern}</small>
                    </span>
                  ))}
                </div>
                <span className="result-note">
                  Попередня евристика за вимовним словником і правилом
                  максимального початку; поділ може бути неоднозначним.
                </span>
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
              Syllabify — курсова робота про автоматичну силабіфікацію
              англійських слів. Починаємо з вебсайту, а далі крок за кроком
              додаватимемо інструменти фонетичного аналізу.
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
