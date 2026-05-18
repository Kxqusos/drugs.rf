export type Coordinates = {
  lat: number;
  lon: number;
};

export type PaidPlan = "tier_1" | "tier_2";

export type Fetcher = typeof fetch;

export type FlowState = {
  cookieConsent: {
    status: "pending" | "accepted";
  };
  auth: {
    step: "register" | "verify-email" | "login" | "authenticated";
    email: string;
    message: string;
  };
  location: {
    status: "unknown" | "ready" | "denied";
    label: string;
    coordinates: Coordinates | null;
  };
  search: {
    status: "idle" | "loading" | "loaded" | "empty" | "ai-handoff" | "error";
    query: string;
    resultCount: number;
    message: string;
  };
  cart: {
    items: string[];
    message: string;
  };
  route: {
    status: "idle" | "built" | "error";
    mapUrl: string | null;
    message: string;
  };
  ai: {
    conversationId: string | null;
    reply: string;
    suggestedSearches: SuggestedSearch[];
  };
  subscription: {
    aiLocked: boolean;
    searchRemaining: number | null;
    aiRemaining: number;
    message: string;
  };
  checkout: {
    status: "idle" | "ready" | "error";
    url: string | null;
    message: string;
  };
};

export type SuggestedSearch = {
  label: string;
  query: string;
};

export type Offer = {
  offer_id: string;
  medicine: {
    name: string;
    dosage?: string | null;
    form?: string | null;
  };
  pharmacy: {
    id: string;
    name: string;
    address: string;
    distance_meters: number;
    is_verified: boolean;
  };
  availability: "in_stock" | "low_stock" | "unknown";
  price_kopeks: number;
};

type ApiEnvelope<T> = {
  data: T;
};

type FlowEvent =
  | { type: "cookieAccepted" }
  | { type: "registered"; email: string }
  | { type: "showLogin" }
  | { type: "showRegister" }
  | { type: "emailVerified"; email: string }
  | { type: "locationReady"; location: Coordinates }
  | { type: "locationDenied" }
  | { type: "searchLoading"; query: string }
  | { type: "searchLoaded"; query: string; resultCount: number }
  | { type: "searchFailed"; message: string }
  | { type: "cartItemAdded"; offerId: string }
  | { type: "routeBuilt"; mapUrl: string }
  | { type: "aiReply"; conversationId: string; reply: string; suggestedSearches: SuggestedSearch[] }
  | { type: "aiSuggestedSearch"; query: string }
  | { type: "quotaExceeded"; feature: "ai" | "search" }
  | { type: "checkoutReady"; url: string }
  | { type: "checkoutFailed"; message: string };

export function createInitialFlowState(): FlowState {
  return {
    cookieConsent: { status: "pending" },
    auth: {
      step: "login",
      email: "",
      message: "Войдите по email и паролю."
    },
    location: {
      status: "unknown",
      label: "Геолокация не запрошена",
      coordinates: null
    },
    search: {
      status: "idle",
      query: "",
      resultCount: 0,
      message: "Введите препарат и найдите ближайшие предложения."
    },
    cart: {
      items: [],
      message: "Корзина пуста"
    },
    route: {
      status: "idle",
      mapUrl: null,
      message: "Выберите аптеку, чтобы построить маршрут."
    },
    ai: {
      conversationId: null,
      reply: "ИИ подсказывает названия для поиска, но не ставит диагнозы.",
      suggestedSearches: []
    },
    subscription: {
      aiLocked: true,
      searchRemaining: null,
      aiRemaining: 0,
      message: "Бесплатно: 5 поисков в день. ИИ доступен после оплаты подписки."
    },
    checkout: {
      status: "idle",
      url: null,
      message: "Оформление подписки через платежный сценарий."
    }
  };
}

export function updateFlowState(state: FlowState, event: FlowEvent): FlowState {
  switch (event.type) {
    case "cookieAccepted":
      return { ...state, cookieConsent: { status: "accepted" } };
    case "registered":
      return {
        ...state,
        auth: {
          step: "verify-email",
          email: event.email,
          message: "Код отправлен на email. Введите 6 цифр для подтверждения."
        }
      };
    case "showLogin":
      return { ...state, auth: { ...state.auth, step: "login", message: "Войдите по email и паролю." } };
    case "showRegister":
      return {
        ...state,
        auth: { ...state.auth, step: "register", message: "Создайте аккаунт, затем подтвердите email." }
      };
    case "emailVerified":
      return {
        ...state,
        auth: { step: "authenticated", email: event.email, message: "Email подтвержден. Сессия активна." }
      };
    case "locationReady":
      return {
        ...state,
        location: {
          status: "ready",
          label: "Геолокация определена",
          coordinates: event.location
        }
      };
    case "locationDenied":
      return {
        ...state,
        location: { status: "denied", label: "Геолокация недоступна", coordinates: null }
      };
    case "searchLoading":
      return {
        ...state,
        search: { ...state.search, status: "loading", query: event.query, message: "Ищем в ближайших аптеках..." }
      };
    case "searchLoaded":
      return {
        ...state,
        search: {
          status: event.resultCount === 0 ? "empty" : "loaded",
          query: event.query,
          resultCount: event.resultCount,
          message:
            event.resultCount === 0
              ? "Ничего не найдено. Попробуйте другое название или категорию."
              : `Найдено предложений: ${event.resultCount}`
        }
      };
    case "searchFailed":
      return { ...state, search: { ...state.search, status: "error", message: event.message } };
    case "cartItemAdded":
      return {
        ...state,
        cart: {
          items: state.cart.items.includes(event.offerId) ? state.cart.items : [...state.cart.items, event.offerId],
          message: "Позиция добавлена в корзину"
        }
      };
    case "routeBuilt":
      return {
        ...state,
        route: { status: "built", mapUrl: event.mapUrl, message: "Маршрут построен" }
      };
    case "aiReply":
      return {
        ...state,
        ai: {
          conversationId: event.conversationId,
          reply: event.reply,
          suggestedSearches: event.suggestedSearches
        },
        subscription: {
          ...state.subscription,
          aiLocked: false,
          message: "ИИ ответил безопасно и предложил поисковые запросы."
        }
      };
    case "aiSuggestedSearch":
      return {
        ...state,
        search: {
          ...state.search,
          status: "ai-handoff",
          query: event.query,
          message: "Запрос перенесен из ИИ в поиск."
        }
      };
    case "quotaExceeded":
      return {
        ...state,
        search:
          event.feature === "search"
            ? {
                ...state.search,
                status: "error",
                message: "Лимит поиска на сегодня исчерпан. Оформите подписку для продолжения."
              }
            : state.search,
        subscription: {
          ...state.subscription,
          aiLocked: event.feature === "ai" ? true : state.subscription.aiLocked,
          message:
            event.feature === "ai"
              ? "Лимит ИИ на сегодня исчерпан. Подписка снимет ограничение."
              : "Лимит поиска на сегодня исчерпан. Оформите подписку для продолжения."
        }
      };
    case "checkoutReady":
      return {
        ...state,
        checkout: { status: "ready", url: event.url, message: "Ссылка на оплату готова." }
      };
    case "checkoutFailed":
      return {
        ...state,
        checkout: { status: "error", url: null, message: event.message }
      };
    default:
      return state;
  }
}

export async function acceptCookieConsent(fetcher: Fetcher = fetch) {
  return postJson(fetcher, "/api/v1/consents/cookie", {
    cookie_policy_accepted: true,
    cookie_policy_version: "2026-04-30",
    categories: ["necessary", "analytics", "functional"]
  });
}

export async function registerUser(
  fetcher: Fetcher,
  email: string,
  password: string,
  privacyPolicyAccepted = true,
  userAgreementAccepted = true
) {
  return postJson(fetcher, "/api/v1/auth/register", {
    email,
    password,
    privacy_policy_accepted: privacyPolicyAccepted,
    user_agreement_accepted: userAgreementAccepted,
    legal_documents_version: "2026-04-30"
  });
}

export async function verifyEmail(fetcher: Fetcher, email: string, code: string) {
  return postJson(fetcher, "/api/v1/auth/verify-email", { email, code });
}

export async function loginUser(fetcher: Fetcher, email: string, password: string) {
  return postJson(fetcher, "/api/v1/auth/login", { email, password });
}

export async function searchOffers(fetcher: Fetcher, query: string, location: Coordinates) {
  const envelope = await postJson<ApiEnvelope<{ results: Offer[] }>>(fetcher, "/api/v1/search", {
    query,
    location,
    radius_km: 10,
    limit: 10
  });

  return envelope.data.results;
}

export async function addCartItem(fetcher: Fetcher, offerId: string) {
  return postJson(fetcher, "/api/v1/cart/items", { offer_id: offerId, quantity: 1 });
}

export async function tryAddCartItem(fetcher: Fetcher, offerId: string) {
  try {
    await addCartItem(fetcher, offerId);
    return true;
  } catch {
    return false;
  }
}

export async function buildRoute(fetcher: Fetcher, pharmacyId: string, origin: Coordinates) {
  const envelope = await postJson<ApiEnvelope<{ map_url: string }>>(fetcher, "/api/v1/routes", {
    pharmacy_id: pharmacyId,
    origin,
    mode: "walking"
  });

  return envelope.data;
}

export async function chatWithAssistant(fetcher: Fetcher, message: string, conversationId?: string | null) {
  const envelope = await postJson<
    ApiEnvelope<{
      conversation_id: string;
      reply: string;
      suggested_searches: SuggestedSearch[];
    }>
  >(fetcher, "/api/v1/ai/chat", {
    conversation_id: conversationId ?? null,
    message
  });

  return envelope.data;
}

export async function createCheckout(fetcher: Fetcher, plan: PaidPlan) {
  const envelope = await postJson<ApiEnvelope<{ confirmation_url: string }>>(
    fetcher,
    "/api/v1/subscriptions/checkout",
    { plan }
  );

  return envelope.data;
}

async function postJson<T = unknown>(fetcher: Fetcher, path: `/api/v1/${string}`, body: unknown): Promise<T> {
  const response = await fetcher(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    credentials: "include",
    body: JSON.stringify(body)
  });

  if (!response.ok) {
    throw new Error(`Request failed: ${path}`);
  }

  return (await response.json()) as T;
}
