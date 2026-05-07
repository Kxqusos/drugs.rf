"use client";

import { LocateFixed, Search } from "lucide-react";
import { useState } from "react";
import SearchResults from "./search-results";

const categories = [
  { label: "простуда", query: "парацетамол" },
  { label: "боль", query: "ибупрофен" },
  { label: "аллергия", query: "цетрин" },
  { label: "желудок", query: "смекта" }
];

type SearchPageClientProps = {
  initialQuery?: string;
};

export default function SearchPageClient({ initialQuery = "цетрин" }: SearchPageClientProps) {
  const [query, setQuery] = useState(initialQuery);
  const [locationLabel, setLocationLabel] = useState("Геолокация не запрошена");

  function onLocate() {
    setLocationLabel("Геолокация будет запрошена браузером");
  }

  return (
    <main className="search-page">
      <section className="page-grid search-hero">
        <div className="search-hero-copy">
          <span className="document-eyebrow">Поиск лекарств</span>
          <h1>Найдите лекарство рядом</h1>
          <p>Введите препарат, разрешите геолокацию и сравните ближайшие аптеки с наличием, ценой и маршрутом.</p>
        </div>

        <form className="search-panel" action="/search">
          <label className="search-field">
            <Search aria-hidden="true" size={20} />
            <span className="sr-only">Название препарата</span>
            <input
              name="q"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Введите название: Нурофен, Цетрин..."
              autoComplete="off"
            />
          </label>

          <div className="search-actions">
            <button className="primary-button" type="submit">
              <Search aria-hidden="true" size={18} />
              Найти рядом
            </button>
            <button className="secondary-button" type="button" onClick={onLocate}>
              <LocateFixed aria-hidden="true" size={18} />
              {locationLabel}
            </button>
          </div>

          <p className="flow-message">
            Бесплатно: 5 поисков в день. Для сохранения корзины и маршрутов войдите в аккаунт.
          </p>
          <p className="auth-legal-links">
            <a href="/legal/cookies">Политика cookie</a>
            <a href="/legal/privacy">Политика конфиденциальности</a>
            <a href="/legal/offer">Пользовательское соглашение</a>
          </p>
        </form>
      </section>

      <section className="page-grid categories search-categories" aria-labelledby="categories-title">
        <div>
          <h2 id="categories-title">Быстрые категории</h2>
          <div className="category-row">
            {categories.map((category) => (
              <button className="category-chip blue interactive-lift" type="button" key={category.label} onClick={() => setQuery(category.query)}>
                {category.label}
              </button>
            ))}
          </div>
        </div>
      </section>

      <div className="page-grid search-results-shell">
        <SearchResults />
      </div>
    </main>
  );
}
