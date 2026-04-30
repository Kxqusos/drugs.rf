const categories = [
  { icon: "❄", label: "простуда", tone: "blue" },
  { icon: "ϟ", label: "боль", tone: "orange" },
  { icon: "✤", label: "аллергия", tone: "green" },
  { icon: "◔", label: "желудок", tone: "purple" }
];

const pharmacies = [
  { name: "Аптека №1", distance: "0,4 км", price: "от 312 ₽", mark: "+", tone: "health" },
  { name: "Планета Здоровья", distance: "0,7 км", price: "от 289 ₽", mark: "◒", tone: "ai" },
  { name: "Горздрав", distance: "1,1 км", price: "от 345 ₽", mark: "+", tone: "primary" }
];

const proofs = [
  { icon: "◇", title: "Проверенные аптеки", text: "Только лицензированные" },
  { icon: "▣", title: "Безопасно и удобно", text: "Ваши данные под защитой" },
  { icon: "◷", title: "Экономия времени", text: "Найдите быстрее рядом" }
];

export default function HomePage() {
  return (
    <main className="page-shell">
      <section className="app-frame" aria-label="Поиск лекарств">
        <header className="topbar">
          <div className="brand">
            <span className="brand-mark" aria-hidden="true">
              <HeartIcon />
            </span>
            <span>Здоровье рядом</span>
          </div>

          <div className="topbar-actions">
            <button className="location-button" type="button" aria-label="Текущая локация">
              <PinIcon />
              <span>Москва, м. Тверская</span>
              <ChevronIcon />
            </button>
            <button className="icon-button" type="button" aria-label="Уведомления">
              <BellIcon />
            </button>
            <button className="icon-button user-button" type="button" aria-label="Профиль">
              <UserIcon />
            </button>
          </div>
        </header>

        <div className="hero">
          <h1>Найдите лекарство рядом</h1>
          <p>Поиск по аптекам и помощь с названием безрецептурных препаратов</p>

          <label className="search-field">
            <SearchIcon />
            <span className="sr-only">Название препарата</span>
            <input placeholder="Введите название: Нурофен, Цетрин..." />
            <button type="button" aria-label="Сканировать штрихкод">
              <BarcodeIcon />
            </button>
          </label>

          <div className="primary-actions">
            <button className="primary-button" type="button">
              <PinIcon />
              <span>Найти рядом</span>
            </button>
            <button className="secondary-button" type="button">
              <SparkIcon />
              <span>Спросить ИИ</span>
            </button>
          </div>
        </div>

        <button className="ai-card" type="button">
          <span className="bot-avatar" aria-hidden="true">
            <span className="bot-face">
              <span />
              <span />
            </span>
          </span>
          <span className="ai-copy">
            <strong>Ваш ИИ-помощник</strong>
            <span>Опишите симптомы или задайте вопрос о препаратах — я помогу.</span>
          </span>
          <span className="ai-arrow" aria-hidden="true">
            <ChevronIcon />
          </span>
        </button>

        <section className="categories" aria-labelledby="categories-title">
          <h2 id="categories-title">Быстрые категории</h2>
          <div className="category-row">
            {categories.map((category) => (
              <button className={`category-chip ${category.tone}`} type="button" key={category.label}>
                <span>{category.icon}</span>
                {category.label}
              </button>
            ))}
          </div>
        </section>

        <section className="nearby" aria-labelledby="nearby-title">
          <div className="section-title">
            <h2 id="nearby-title">Аптеки рядом</h2>
            <button type="button">
              Смотреть на карте
              <ChevronIcon />
            </button>
          </div>

          <div className="results-layout">
            <div className="pharmacy-list">
              {pharmacies.map((pharmacy) => (
                <button className="pharmacy-row" type="button" key={pharmacy.name}>
                  <span className={`pharmacy-logo ${pharmacy.tone}`}>{pharmacy.mark}</span>
                  <span className="pharmacy-info">
                    <strong>{pharmacy.name}</strong>
                    <span>
                      <SmallPinIcon />
                      {pharmacy.distance}
                    </span>
                  </span>
                  <span className="availability">В наличии</span>
                  <span className="price">{pharmacy.price}</span>
                  <ChevronIcon />
                </button>
              ))}
            </div>

            <MapPanel />
          </div>
        </section>

        <footer className="proof-strip" aria-label="Преимущества">
          {proofs.map((proof) => (
            <div className="proof-item" key={proof.title}>
              <span>{proof.icon}</span>
              <div>
                <strong>{proof.title}</strong>
                <p>{proof.text}</p>
              </div>
            </div>
          ))}
        </footer>
      </section>
    </main>
  );
}

function MapPanel() {
  return (
    <div className="map-panel" aria-label="Карта ближайших аптек">
      <div className="map-grid" />
      <span className="map-pin pin-a">✚</span>
      <span className="map-pin pin-b">✚</span>
      <span className="map-pin pin-c">✚</span>
      <span className="user-pin" />
      <button className="map-locate" type="button" aria-label="Определить местоположение">
        ⊙
      </button>
    </div>
  );
}

function HeartIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 20s-7-4.4-9.4-8.5C.6 8.1 2.8 4 6.7 4c2.1 0 3.5 1.1 4.3 2.2C11.8 5.1 13.2 4 15.3 4c3.9 0 6.1 4.1 4.1 7.5C17 15.6 12 20 12 20Z" />
      <path d="M12 8.5v6.2M8.9 11.6h6.2" />
    </svg>
  );
}

function PinIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 21s6-5.2 6-11a6 6 0 1 0-12 0c0 5.8 6 11 6 11Z" />
      <circle cx="12" cy="10" r="2" />
    </svg>
  );
}

function SmallPinIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 21s6-5.2 6-11a6 6 0 1 0-12 0c0 5.8 6 11 6 11Z" />
      <circle cx="12" cy="10" r="2" />
    </svg>
  );
}

function ChevronIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="m9 5 7 7-7 7" />
    </svg>
  );
}

function BellIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M18 16H6l1.4-2.2V10a4.6 4.6 0 0 1 9.2 0v3.8L18 16Z" />
      <path d="M10 18a2 2 0 0 0 4 0" />
    </svg>
  );
}

function UserIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="12" cy="8" r="3.2" />
      <path d="M5.5 19a6.5 6.5 0 0 1 13 0" />
    </svg>
  );
}

function SearchIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="10.7" cy="10.7" r="5.7" />
      <path d="m15 15 5 5" />
    </svg>
  );
}

function BarcodeIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M4 7V4h3M17 4h3v3M20 17v3h-3M7 20H4v-3M8 8v8M11 8v8M14 8v8M17 8v8" />
    </svg>
  );
}

function SparkIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 3 13.8 8.2 19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3ZM18.5 14l.9 2.6L22 17.5l-2.6.9-.9 2.6-.9-2.6-2.6-.9 2.6-.9.9-2.6Z" />
    </svg>
  );
}
