import { describe, expect, it, vi } from "vitest";

import {
  acceptCookieConsent,
  addCartItem,
  buildRoute,
  chatWithAssistant,
  createCheckout,
  createInitialFlowState,
  loginUser,
  registerUser,
  searchOffers,
  tryAddCartItem,
  updateFlowState,
  verifyEmail
} from "../app/flow-model";

const okJson = (data: unknown) =>
  Promise.resolve({
    ok: true,
    json: () => Promise.resolve(data)
  } as Response);

describe("flow api client", () => {
  it("calls only /api/v1 endpoints for consent, auth, search, cart, route, AI, and checkout flows", async () => {
    const fetcher = vi.fn((url: RequestInfo | URL) => {
      const path = url.toString();

      if (path === "/api/v1/search") {
        return okJson({ data: { results: [] } });
      }

      if (path === "/api/v1/ai/chat") {
        return okJson({ data: { suggested_searches: [] } });
      }

      if (path === "/api/v1/subscriptions/checkout") {
        return okJson({ data: { confirmation_url: "https://pay.example.test/checkout" } });
      }

      return okJson({ data: {} });
    });

    await acceptCookieConsent(fetcher);
    await registerUser(fetcher, "person@example.test", "long-password-123");
    await verifyEmail(fetcher, "person@example.test", "123456");
    await loginUser(fetcher, "person@example.test", "long-password-123");
    await searchOffers(fetcher, "цетрин", { lat: 55.76, lon: 37.64 });
    await addCartItem(fetcher, "offer-1");
    await buildRoute(fetcher, "pharmacy-1", { lat: 55.76, lon: 37.64 });
    await chatWithAssistant(fetcher, "Что можно искать при аллергии?");
    await createCheckout(fetcher, "tier_1");

    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      "/api/v1/consents/cookie",
      "/api/v1/auth/register",
      "/api/v1/auth/verify-email",
      "/api/v1/auth/login",
      "/api/v1/search",
      "/api/v1/cart/items",
      "/api/v1/routes",
      "/api/v1/ai/chat",
      "/api/v1/subscriptions/checkout"
    ]);
  });

  it("keeps cart interactions non-throwing when the cart API is unavailable", async () => {
    const fetcher = vi.fn(() =>
      Promise.resolve({
        ok: false,
        json: () => Promise.resolve({ detail: "backend unavailable" })
      } as Response)
    );

    await expect(tryAddCartItem(fetcher, "offer-1")).resolves.toBe(false);
    expect(fetcher).toHaveBeenCalledWith(
      "/api/v1/cart/items",
      expect.objectContaining({
        method: "POST",
        credentials: "include"
      })
    );
  });
});

describe("flow state", () => {
  it("tracks first-visit consent, auth verification, location, search, cart, route, AI handoff, quotas, and checkout", () => {
    let state = createInitialFlowState();

    expect(state.cookieConsent.status).toBe("pending");
    expect(state.auth.step).toBe("login");
    expect(state.location.status).toBe("unknown");
    expect(state.subscription.aiLocked).toBe(true);

    state = updateFlowState(state, { type: "cookieAccepted" });
    state = updateFlowState(state, { type: "registered", email: "person@example.test" });
    state = updateFlowState(state, { type: "emailVerified", email: "person@example.test" });
    state = updateFlowState(state, { type: "locationReady", location: { lat: 55.76, lon: 37.64 } });
    state = updateFlowState(state, { type: "searchLoaded", query: "цетрин", resultCount: 2 });
    state = updateFlowState(state, { type: "cartItemAdded", offerId: "offer-1" });
    state = updateFlowState(state, { type: "routeBuilt", mapUrl: "https://maps.test/route" });
    state = updateFlowState(state, { type: "aiSuggestedSearch", query: "цетрин" });
    state = updateFlowState(state, { type: "quotaExceeded", feature: "ai" });
    state = updateFlowState(state, { type: "checkoutReady", url: "https://pay.example.test/checkout" });

    expect(state.cookieConsent.status).toBe("accepted");
    expect(state.auth.step).toBe("authenticated");
    expect(state.location.label).toBe("Геолокация определена");
    expect(state.search.query).toBe("цетрин");
    expect(state.search.status).toBe("ai-handoff");
    expect(state.cart.items).toEqual(["offer-1"]);
    expect(state.route.mapUrl).toBe("https://maps.test/route");
    expect(state.subscription.message).toContain("Лимит ИИ");
    expect(state.checkout.url).toBe("https://pay.example.test/checkout");
  });

  it("uses an explicit empty state when search returns no offers", () => {
    const state = updateFlowState(createInitialFlowState(), {
      type: "searchLoaded",
      query: "редкий препарат",
      resultCount: 0
    });

    expect(state.search.status).toBe("empty");
    expect(state.search.message).toContain("Ничего не найдено");
  });

  it("marks search quota exhaustion in the search state and subscription message", () => {
    const state = updateFlowState(createInitialFlowState(), { type: "quotaExceeded", feature: "search" });

    expect(state.search.status).toBe("error");
    expect(state.search.message).toContain("Лимит поиска");
    expect(state.subscription.message).toContain("Лимит поиска");
  });
});
