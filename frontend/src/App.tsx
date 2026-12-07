import './App.css'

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
              Тут з’явиться аналізатор: введеш слово — побачиш вимову, поділ і
              структуру складів.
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
              <span className="coming-soon">Незабаром</span>
            </div>
            <label className="input-label" htmlFor="word-input">
              Введи англійське слово
            </label>
            <div className="input-row">
              <input
                id="word-input"
                type="text"
                placeholder="Наприклад, wonderful"
                disabled
              />
              <button type="button" disabled>
                Аналізувати <span aria-hidden="true">→</span>
              </button>
            </div>
            <p className="preview-hint">
              Інтерактивний аналіз додамо наступним етапом розробки.
            </p>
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
