"use client";

import { LocateFixed, Search } from "lucide-react";
import Link from "next/link";
import { FormEvent, useMemo, useState } from "react";
import {
  Coordinates,
  Offer,
  addCartItem,
  buildRoute,
  createInitialFlowState,
  searchOffers,
  updateFlowState
} from "../flow-model";
import SearchResults, { fallbackOffers } from "./search-results";

const categories = [
  { label: "простуда", query: "парацетамол" },
  { label: "боль", query: "ибупрофен" },
  { label: "аллергия", query: "цетрин" },
  { label: "желудок", query: "смекта" }
];

type SearchPageClientProps = {
  initialQuery?: string;
  yandexApiKey?: string;
};

const defaultLocation: Coordinates = { lat: 47.222078, lon: 39.720349 };

export default function SearchPageClient({ initialQuery = "цетрин", yandexApiKey }: SearchPageClientProps) {
  const [flow, setFlow] = useState(createInitialFlowState);
  const [query, setQuery] = useState(initialQuery);
  const [offers, setOffers] = useState<Offer[]>(fallbackOffers);
  const [locationLabel, setLocationLabel] = useState("Геолокация не запрошена");
  const cartCount = useMemo(() => flow.cart.items.length, [flow.cart.items.length]);

  function onLocate() {
    if (!navigator.geolocation) {
      setLocationLabel("Геолокация недоступна");
      setFlow((state) => updateFlowState(state, { type: "locationDenied" }));
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocationLabel("Геолокация определена");
        setFlow((state) =>
          updateFlowState(state, {
            type: "locationReady",
            location: { lat: position.coords.latitude, lon: position.coords.longitude }
          })
        );
      },
      () => {
        setLocationLabel("Геолокация недоступна");
        setFlow((state) => updateFlowState(state, { type: "locationDenied" }));
      }
    );
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedQuery = query.trim();

    if (trimmedQuery.length < 2) {
      setFlow((state) => updateFlowState(state, { type: "searchFailed", message: "Введите минимум 2 символа." }));
      return;
    }

    if (flow.auth.step !== "authenticated") {
      setFlow((state) => updateFlowState(state, { type: "searchFailed", message: "Войдите, чтобы искать лекарства рядом." }));
      return;
    }

    setFlow((state) => updateFlowState(state, { type: "searchLoading", query: trimmedQuery }));

    try {
      const results = await searchOffers(fetch, trimmedQuery, flow.location.coordinates ?? defaultLocation);
      setOffers(results);
      setFlow((state) => updateFlowState(state, { type: "searchLoaded", query: trimmedQuery, resultCount: results.length }));
    } catch {
      setOffers(fallbackOffers);
      setFlow((state) =>
        updateFlowState(state, { type: "searchFailed", message: "Поиск временно недоступен. Показаны демо-предложения." })
      );
    }
  }

  async function onAddCartItem(offer: Offer) {
    try {
      await addCartItem(fetch, offer.offer_id);
    } finally {
      setFlow((state) => updateFlowState(state, { type: "cartItemAdded", offerId: offer.offer_id }));
    }
  }

  async function onBuildRoute(offer: Offer) {
    try {
      const route = await buildRoute(fetch, offer.pharmacy.id, flow.location.coordinates ?? defaultLocation);
      setFlow((state) => updateFlowState(state, { type: "routeBuilt", mapUrl: route.map_url }));
    } catch {
      setFlow((state) => ({
        ...state,
        route: { ...state.route, status: "error", message: "Маршрут временно недоступен." }
      }));
    }
  }

  return (
    <main className="search-page">
      <section className="page-grid search-hero">
        <div className="search-hero-copy">
          <span className="document-eyebrow">Поиск лекарств</span>
          <h1>Найдите лекарство рядом</h1>
          <p>Введите препарат, разрешите геолокацию и сравните ближайшие аптеки с наличием, ценой и маршрутом.</p>
        </div>

        <form className="search-panel" action="/search" onSubmit={onSubmit}>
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
            Бесплатно: 5 поисков в день. {flow.search.message}
          </p>
          <Link className="auth-inline-link" href="/auth">
            Войти для поиска, корзины и маршрутов
          </Link>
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
        <SearchResults
          cartCount={cartCount}
          offers={offers}
          routeMessage={flow.route.message}
          yandexApiKey={yandexApiKey}
          onAddCartItem={onAddCartItem}
          onBuildRoute={onBuildRoute}
        />
      </div>
    </main>
  );
}
