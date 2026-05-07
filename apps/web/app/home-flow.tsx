"use client";

import { FormEvent, useMemo, useState } from "react";

import {
  Offer,
  acceptCookieConsent,
  addCartItem,
  buildRoute,
  chatWithAssistant,
  createCheckout,
  createInitialFlowState,
  loginUser,
  registerUser,
  searchOffers,
  updateFlowState,
  verifyEmail
} from "./flow-model";

const categories = [
  { icon: "❄", label: "простуда", query: "парацетамол" },
  { icon: "ϟ", label: "боль", query: "ибупрофен" },
  { icon: "✤", label: "аллергия", query: "цетрин" },
  { icon: "◔", label: "желудок", query: "смекта" }
];

const fallbackOffers: Offer[] = [
  {
    offer_id: "demo-offer-1",
    medicine: { name: "Цетрин", dosage: "10 мг", form: "таблетки" },
    pharmacy: {
      id: "demo-pharmacy-1",
      name: "Аптека №1",
      address: "Тверская ул., 7",
      distance_meters: 420,
      is_verified: true
    },
    availability: "in_stock",
    price_kopeks: 31200
  },
  {
    offer_id: "demo-offer-2",
    medicine: { name: "Цетрин", dosage: "10 мг", form: "таблетки" },
    pharmacy: {
      id: "demo-pharmacy-2",
      name: "Планета Здоровья",
      address: "Большая Дмитровка, 12",
      distance_meters: 710,
      is_verified: true
    },
    availability: "low_stock",
    price_kopeks: 28900
  },
  {
    offer_id: "demo-offer-3",
    medicine: { name: "Цетрин", dosage: "10 мг", form: "таблетки" },
    pharmacy: {
      id: "demo-pharmacy-3",
      name: "Горздрав",
      address: "Страстной б-р, 4",
      distance_meters: 1100,
      is_verified: true
    },
    availability: "in_stock",
    price_kopeks: 34500
  }
];

const defaultLocation = { lat: 55.76, lon: 37.64 };

export default function HomeFlow() {
  const [flow, setFlow] = useState(createInitialFlowState);
  const [query, setQuery] = useState("цетрин");
  const [offers, setOffers] = useState<Offer[]>(fallbackOffers);
  const [email, setEmail] = useState("person@example.test");
  const [password, setPassword] = useState("long-password-123");
  const [code, setCode] = useState("123456");
  const [privacyPolicyAccepted, setPrivacyPolicyAccepted] = useState(false);
  const [userAgreementAccepted, setUserAgreementAccepted] = useState(false);
  const [aiMessage, setAiMessage] = useState("Что можно искать при аллергии?");

  const selectedLocation = flow.location.coordinates ?? defaultLocation;
  const bestOffer = offers[0];
  const primarySuggestedSearch = flow.ai.suggestedSearches[0];

  const formattedCart = useMemo(() => {
    if (flow.cart.items.length === 0) {
      return "0 позиций";
    }

    return `${flow.cart.items.length} поз.`;
  }, [flow.cart.items.length]);

  async function onAcceptCookies() {
    try {
      await acceptCookieConsent();
    } finally {
      setFlow((state) => updateFlowState(state, { type: "cookieAccepted" }));
    }
  }

  async function onRegister(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await registerUser(fetch, email, password, privacyPolicyAccepted, userAgreementAccepted);
    setFlow((state) => updateFlowState(state, { type: "registered", email }));
  }

  async function onVerify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await verifyEmail(fetch, email, code);
    setFlow((state) => updateFlowState(state, { type: "emailVerified", email }));
  }

  async function onLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await loginUser(fetch, email, password);
    setFlow((state) => updateFlowState(state, { type: "emailVerified", email }));
  }

  function onLocate() {
    if (!navigator.geolocation) {
      setFlow((state) => updateFlowState(state, { type: "locationDenied" }));
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setFlow((state) =>
          updateFlowState(state, {
            type: "locationReady",
            location: {
              lat: position.coords.latitude,
              lon: position.coords.longitude
            }
          })
        );
      },
      () => {
        setFlow((state) => updateFlowState(state, { type: "locationDenied" }));
      }
    );
  }

  async function onSearch(nextQuery = query) {
    const trimmedQuery = nextQuery.trim();
    if (trimmedQuery.length < 2) {
      setFlow((state) => updateFlowState(state, { type: "searchFailed", message: "Введите минимум 2 символа." }));
      return;
    }

    setQuery(trimmedQuery);
    setFlow((state) => updateFlowState(state, { type: "searchLoading", query: trimmedQuery }));

    try {
      const results = await searchOffers(fetch, trimmedQuery, selectedLocation);
      setOffers(results);
      setFlow((state) =>
        updateFlowState(state, {
          type: "searchLoaded",
          query: trimmedQuery,
          resultCount: results.length
        })
      );
    } catch {
      setFlow((state) =>
        updateFlowState(state, {
          type: "searchFailed",
          message: "Поиск временно недоступен. Показаны демо-предложения."
        })
      );
    }
  }

  async function onAddCartItem(offer: Offer) {
    await addCartItem(fetch, offer.offer_id);
    setFlow((state) => updateFlowState(state, { type: "cartItemAdded", offerId: offer.offer_id }));
  }

  async function onBuildRoute(offer: Offer) {
    const route = await buildRoute(fetch, offer.pharmacy.id, selectedLocation);
    setFlow((state) => updateFlowState(state, { type: "routeBuilt", mapUrl: route.map_url }));
  }

  async function onAskAi(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (flow.subscription.aiLocked) {
      setFlow((state) => updateFlowState(state, { type: "quotaExceeded", feature: "ai" }));
      return;
    }

    const response = await chatWithAssistant(fetch, aiMessage, flow.ai.conversationId);
    setFlow((state) =>
      updateFlowState(state, {
        type: "aiReply",
        conversationId: response.conversation_id,
        reply: response.reply,
        suggestedSearches: response.suggested_searches
      })
    );
  }

  async function onSuggestedSearch(nextQuery: string) {
    setFlow((state) => updateFlowState(state, { type: "aiSuggestedSearch", query: nextQuery }));
    await onSearch(nextQuery);
  }

  async function onCheckout() {
    try {
      const checkout = await createCheckout(fetch, "tier_1");
      setFlow((state) => updateFlowState(state, { type: "checkoutReady", url: checkout.confirmation_url }));
    } catch {
      setFlow((state) =>
        updateFlowState(state, {
          type: "checkoutFailed",
          message: "Не удалось получить ссылку YooKassa. Попробуйте позже."
        })
      );
    }
  }

  return (
    <main className="page-shell">
      <section className="app-frame" aria-label="Поиск лекарств">
        {flow.cookieConsent.status === "pending" ? (
          <section className="cookie-banner" aria-label="Согласие на cookie">
            <div>
              <strong>Cookie и аналитика</strong>
              <p>Используем необходимые, функциональные и анонимные аналитические cookie.</p>
              <a href="/legal/cookies">Политика cookie</a>
            </div>
            <button type="button" onClick={onAcceptCookies}>
              Принять
            </button>
          </section>
        ) : null}

        <header className="topbar">
          <div className="brand">
            <span className="brand-mark" aria-hidden="true">
              <HeartIcon />
            </span>
            <span>Здоровье рядом</span>
          </div>

          <div className="topbar-actions">
            <button className="location-button" type="button" aria-label="Текущая локация" onClick={onLocate}>
              <PinIcon />
              <span>{flow.location.label}</span>
              <ChevronIcon />
            </button>
            <button className="status-pill" type="button">
              Корзина: {formattedCart}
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
            <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Введите название: Нурофен, Цетрин..." />
            <button type="button" aria-label="Сканировать штрихкод">
              <BarcodeIcon />
            </button>
          </label>

          <div className="primary-actions">
            <button className="primary-button" type="button" onClick={() => onSearch()}>
              <PinIcon />
              <span>Найти рядом</span>
            </button>
            <button className="secondary-button" type="button">
              <SparkIcon />
              <span>Спросить ИИ</span>
            </button>
          </div>
          <p className="flow-message">{flow.search.message}</p>
        </div>

        <section className="flow-grid" aria-label="Пользовательские сценарии">
          <AuthPanel
            flow={flow}
            email={email}
            password={password}
            code={code}
            privacyPolicyAccepted={privacyPolicyAccepted}
            userAgreementAccepted={userAgreementAccepted}
            onEmailChange={setEmail}
            onPasswordChange={setPassword}
            onCodeChange={setCode}
            onPrivacyPolicyAcceptedChange={setPrivacyPolicyAccepted}
            onUserAgreementAcceptedChange={setUserAgreementAccepted}
            onRegister={onRegister}
            onVerify={onVerify}
            onLogin={onLogin}
            onShowLogin={() => setFlow((state) => updateFlowState(state, { type: "showLogin" }))}
            onShowRegister={() => setFlow((state) => updateFlowState(state, { type: "showRegister" }))}
          />

          <section className="ai-panel" aria-label="ИИ чат">
            <div className="panel-title">
              <span className="bot-avatar small" aria-hidden="true">
                <span className="bot-face">
                  <span />
                  <span />
                </span>
              </span>
              <div>
                <h2>Ваш ИИ-помощник</h2>
                <p>{flow.subscription.message}</p>
                {flow.subscription.aiLocked ? <strong className="locked-copy">ИИ доступен после оплаты</strong> : null}
              </div>
            </div>

            <form onSubmit={onAskAi} className="inline-form">
              <input value={aiMessage} onChange={(event) => setAiMessage(event.target.value)} aria-label="Сообщение ИИ" />
              <button type="submit">Отправить</button>
            </form>

            <p className="assistant-reply">{flow.ai.reply}</p>

            <div className="suggestions-row">
              {(flow.ai.suggestedSearches.length > 0 ? flow.ai.suggestedSearches : [{ label: "Искать Цетрин", query: "цетрин" }]).map(
                (suggestion) => (
                  <button type="button" key={suggestion.query} onClick={() => onSuggestedSearch(suggestion.query)}>
                    {suggestion.label}
                  </button>
                )
              )}
            </div>

            <button className="checkout-button" type="button" onClick={onCheckout}>
              Подключить AI через YooKassa
            </button>
            {flow.checkout.url ? <a href={flow.checkout.url}>Перейти к оплате YooKassa</a> : <span>{flow.checkout.message}</span>}
            {primarySuggestedSearch ? <span className="flow-message">Готовый запрос: {primarySuggestedSearch.query}</span> : null}
          </section>
        </section>

        <section className="categories" aria-labelledby="categories-title">
          <h2 id="categories-title">Быстрые категории</h2>
          <div className="category-row">
            {categories.map((category) => (
              <button className="category-chip" type="button" key={category.label} onClick={() => onSuggestedSearch(category.query)}>
                <span>{category.icon}</span>
                {category.label}
              </button>
            ))}
          </div>
        </section>

        <section className="nearby" aria-labelledby="nearby-title">
          <div className="section-title">
            <h2 id="nearby-title">Аптеки рядом</h2>
            <button type="button" disabled={!bestOffer} onClick={() => bestOffer && onBuildRoute(bestOffer)}>
              Смотреть на карте
              <ChevronIcon />
            </button>
          </div>

          <div className="results-layout">
            <div className="pharmacy-list">
              {offers.length === 0 ? (
                <p className="empty-state">Ничего не найдено. Попробуйте другой запрос.</p>
              ) : (
                offers.map((offer) => (
                  <article className="pharmacy-row" key={offer.offer_id}>
                    <span className="pharmacy-logo health">+</span>
                    <span className="pharmacy-info">
                      <strong>{offer.pharmacy.name}</strong>
                      <span>
                        <SmallPinIcon />
                        {formatDistance(offer.pharmacy.distance_meters)}
                      </span>
                    </span>
                    <span className="availability">{offer.availability === "low_stock" ? "Мало" : "В наличии"}</span>
                    <span className="price">{formatPrice(offer.price_kopeks)}</span>
                    <span className="row-actions">
                      <button type="button" onClick={() => onAddCartItem(offer)}>
                        В корзину
                      </button>
                      <button type="button" onClick={() => onBuildRoute(offer)}>
                        Маршрут
                      </button>
                    </span>
                  </article>
                ))
              )}
            </div>

            <MapPanel routeMessage={flow.route.message} mapUrl={flow.route.mapUrl} />
          </div>
        </section>
      </section>
    </main>
  );
}

type AuthPanelProps = {
  flow: ReturnType<typeof createInitialFlowState>;
  email: string;
  password: string;
  code: string;
  privacyPolicyAccepted: boolean;
  userAgreementAccepted: boolean;
  onEmailChange: (value: string) => void;
  onPasswordChange: (value: string) => void;
  onCodeChange: (value: string) => void;
  onPrivacyPolicyAcceptedChange: (value: boolean) => void;
  onUserAgreementAcceptedChange: (value: boolean) => void;
  onRegister: (event: FormEvent<HTMLFormElement>) => void;
  onVerify: (event: FormEvent<HTMLFormElement>) => void;
  onLogin: (event: FormEvent<HTMLFormElement>) => void;
  onShowLogin: () => void;
  onShowRegister: () => void;
};

function AuthPanel(props: AuthPanelProps) {
  const isVerification = props.flow.auth.step === "verify-email";
  const isLogin = props.flow.auth.step === "login";

  return (
    <section className="auth-panel" aria-label="Регистрация и вход">
      <div className="panel-title">
        <h2>{props.flow.auth.step === "authenticated" ? "Аккаунт активен" : isLogin ? "Вход" : "Регистрация"}</h2>
        <p>{props.flow.auth.message}</p>
      </div>

      {props.flow.auth.step === "authenticated" ? (
        <p className="auth-success">Вы вошли как {props.flow.auth.email}</p>
      ) : (
        <form className="auth-form" onSubmit={isVerification ? props.onVerify : isLogin ? props.onLogin : props.onRegister}>
          <label>
            Email
            <input value={props.email} onChange={(event) => props.onEmailChange(event.target.value)} type="email" />
          </label>
          {!isVerification ? (
            <label>
              Пароль
              <input value={props.password} onChange={(event) => props.onPasswordChange(event.target.value)} type="password" />
            </label>
          ) : (
            <label>
              Код подтверждения
              <input value={props.code} onChange={(event) => props.onCodeChange(event.target.value)} inputMode="numeric" />
            </label>
          )}
          {!isVerification && !isLogin ? (
            <div className="legal-checks">
              <label>
                <input
                  checked={props.privacyPolicyAccepted}
                  onChange={(event) => props.onPrivacyPolicyAcceptedChange(event.target.checked)}
                  type="checkbox"
                  required
                />
                <span>Политика конфиденциальности</span>
              </label>
              <label>
                <input
                  checked={props.userAgreementAccepted}
                  onChange={(event) => props.onUserAgreementAcceptedChange(event.target.checked)}
                  type="checkbox"
                  required
                />
                <span>Пользовательское соглашение</span>
              </label>
            </div>
          ) : null}
          <button
            type="submit"
            disabled={!isVerification && !isLogin && (!props.privacyPolicyAccepted || !props.userAgreementAccepted)}
          >
            {isVerification ? "Подтвердить email" : isLogin ? "Войти" : "Зарегистрироваться"}
          </button>
        </form>
      )}

      <p className="auth-legal-links">
        <a href="/legal/privacy">Политика конфиденциальности</a>
        <a href="/legal/offer">Пользовательское соглашение</a>
      </p>

      <div className="auth-switcher">
        <button type="button" onClick={props.onShowRegister}>
          Регистрация
        </button>
        <button type="button" onClick={props.onShowLogin}>
          Вход
        </button>
      </div>
    </section>
  );
}

function MapPanel({ routeMessage, mapUrl }: { routeMessage: string; mapUrl: string | null }) {
  return (
    <div className="map-panel" aria-label="Карта ближайших аптек">
      <div className="map-grid" />
      <span className="map-pin pin-a">✚</span>
      <span className="map-pin pin-b">✚</span>
      <span className="map-pin pin-c">✚</span>
      <span className="user-pin" />
      <span className="route-status">{routeMessage}</span>
      {mapUrl ? <a href={mapUrl}>Открыть карту</a> : null}
    </div>
  );
}

function formatPrice(priceKopeks: number) {
  return `от ${Math.round(priceKopeks / 100)} ₽`;
}

function formatDistance(distanceMeters: number) {
  return distanceMeters >= 1000 ? `${(distanceMeters / 1000).toFixed(1).replace(".", ",")} км` : `${distanceMeters} м`;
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
  return <PinIcon />;
}

function ChevronIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="m9 5 7 7-7 7" />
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
