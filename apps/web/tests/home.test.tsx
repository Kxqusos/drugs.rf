import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import React from "react";
import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";

import RootLayout from "../app/layout";
import AuthPage from "../app/auth/page";
import AuthLoading from "../app/auth/loading";
import { AuthFormView } from "../app/auth/auth-form";
import AssistantPage from "../app/assistant/page";
import AssistantLoading from "../app/assistant/loading";
import PageLoading from "../app/components/page-loading";
import CookieTermsPage from "../app/legal/cookies/page";
import LegalLoading from "../app/legal/loading";
import OfferPage from "../app/legal/offer/page";
import PrivacyPage from "../app/legal/privacy/page";
import SearchPage from "../app/search/page";
import SearchLoading from "../app/search/loading";
import SubscriptionCheckoutPage from "../app/subscriptions/checkout/page";
import SubscriptionsPage from "../app/subscriptions/page";
import SubscriptionsLoading from "../app/subscriptions/loading";
import { getCheckoutPlanId } from "../app/subscriptions/subscription-plans";
import HomePage from "../app/page";

const providerNamePattern = new RegExp(`${"Yoo"}${"Kassa"}|${"Ю"}${"Kassa"}`, "i");

describe("HomePage", () => {
  it("renders a focused entry to the dedicated search page", () => {
    const html = renderToString(React.createElement(HomePage));

    expect(html).toContain("Поиск лекарств");
    expect(html).toContain('href="/search"');
  });
});

describe("SearchPage", () => {
  it("renders medicine search workflow without the AI chat form", () => {
    const html = renderToString(React.createElement(SearchPage));

    expect(html).toContain("Найдите лекарство рядом");
    expect(html).toContain("Быстрые категории");
    expect(html).toContain("Аптеки рядом");
    expect(html).toContain("Аптека №1");
    expect(html).toContain("Построить маршрут");
    expect(html).toContain("Корзина: 0 позиций");
    expect(html).toContain('href="/auth"');
    expect(html).toContain("Ключ карт");
    expect(html).not.toContain('name="assistant_message"');
    expect(html).not.toContain("Ваш ИИ-помощник");
  });

  it("lets the gateway validate cookie-backed auth instead of blocking search on local auth state", () => {
    const client = readFileSync(resolve(__dirname, "../app/search/search-page-client.tsx"), "utf8");

    expect(client).toContain("await searchOffers");
    expect(client).not.toContain('flow.auth.step !== "authenticated"');
  });

  it("renders first-visit legal consent and auth agreements without provider-specific payment copy", () => {
    const html = renderToString(React.createElement(SearchPage));

    expect(html).toContain("Политика cookie");
    expect(html).toContain("Политика конфиденциальности");
    expect(html).toContain("Пользовательское соглашение");
    expect(html).toContain("Бесплатно: 5 поисков в день");
    expect(html).not.toMatch(providerNamePattern);
  });

  it("marks the search route dynamic so query-string handoff is rendered at the route", () => {
    const page = readFileSync(resolve(__dirname, "../app/search/page.tsx"), "utf8");

    expect(page).toContain('export const dynamic = "force-dynamic"');
    expect(page).toContain("use(searchParams)");
  });
});

describe("AssistantPage", () => {
  it("renders a full AI assistant page with safe search handoff and subscription action", () => {
    const html = renderToString(React.createElement(AssistantPage));

    expect(html).toContain("ИИ-помощник");
    expect(html).toContain("Не ставит диагноз");
    expect(html).toContain('name="assistant_message"');
    expect(html).toContain('href="/search?q=');
    expect(html).toContain('href="/subscriptions"');
    expect(html).toContain("Лимит ИИ");
    expect(html).not.toMatch(providerNamePattern);
    expect(html).not.toContain("Аптеки рядом");
  });
});

describe("Frontend provider-neutral copy", () => {
  it("does not contain direct payment provider names in frontend app or tests", () => {
    const files = [
      "../app/flow-model.ts",
      "../app/home-flow.tsx",
      "../app/assistant/page.tsx",
      "../app/subscriptions/page.tsx",
      "./flow-model.test.ts",
      "./home.test.tsx"
    ];

    const content = files.map((file) => readFileSync(resolve(__dirname, file), "utf8")).join("\n");

    expect(content).not.toMatch(providerNamePattern);
  });
});

describe("SubscriptionsPage", () => {
  it("renders free, plus, and premium plans without provider-specific payment copy", () => {
    const html = renderToString(React.createElement(SubscriptionsPage));

    expect(html).toContain("Free");
    expect(html).toContain("Plus");
    expect(html).toContain("Premium");
    expect(html).toContain("Оформить подписку");
    expect(html).not.toMatch(providerNamePattern);
  });

  it("maps public plan slugs to backend checkout ids", () => {
    expect(getCheckoutPlanId("free")).toBe("free");
    expect(getCheckoutPlanId("plus")).toBe("tier_1");
    expect(getCheckoutPlanId("premium")).toBe("tier_2");
  });

  it("renders a full checkout route for paid subscription CTAs", () => {
    const CheckoutPage = SubscriptionCheckoutPage as React.ComponentType<{ searchParams: { plan: string } }>;
    const html = renderToString(
      React.createElement(CheckoutPage, {
        searchParams: { plan: "tier_1" }
      })
    );

    expect(html).toContain("Оформление подписки");
    expect(html).toContain("Plus");
    expect(html).toContain("Подтвердить подписку");
    expect(html).not.toMatch(providerNamePattern);
  });

  it("unwraps checkout search params through React.use for Next dynamic APIs", () => {
    const page = readFileSync(resolve(__dirname, "../app/subscriptions/checkout/page.tsx"), "utf8");

    expect(page).toContain("use(searchParams)");
  });
});

describe("RootLayout shell", () => {
  it("renders shared header and footer navigation without provider-specific payment copy", () => {
    const html = renderToString(
      React.createElement(RootLayout, {
        children: React.createElement("main", null, "Контент страницы")
      })
    );

    expect(html).toContain('href="/search"');
    expect(html).toContain('href="/assistant"');
    expect(html).toContain('href="/subscriptions"');
    expect(html).toContain('href="/auth"');
    expect(html).toContain('href="/legal/cookies"');
    expect(html).toContain('href="/legal/offer"');
    expect(html).toContain('href="/legal/privacy"');
    expect(html).not.toMatch(providerNamePattern);
  });

  it("renders the shared page loading state", () => {
    const html = renderToString(React.createElement(PageLoading));

    expect(html).toContain("page-loading");
    expect(html).toContain("Загружаем страницу");
  });

  it("renders route-level loading states through the shared component", () => {
    for (const Loading of [SearchLoading, AssistantLoading, AuthLoading, SubscriptionsLoading, LegalLoading]) {
      const html = renderToString(React.createElement(Loading));

      expect(html).toContain("page-loading");
      expect(html).toContain("Загружаем страницу");
    }
  });
});

describe("Legal document pages", () => {
  it("renders full cookie terms page", () => {
    const html = renderToString(React.createElement(CookieTermsPage));

    expect(html).toContain("Условия использования cookie");
    expect(html.match(/data-document-section=/g)?.length).toBeGreaterThanOrEqual(6);
    expect(html).toContain('href="/legal/privacy"');
    expect(html).toContain('href="/legal/offer"');
  });

  it("renders full offer page", () => {
    const html = renderToString(React.createElement(OfferPage));

    expect(html).toContain("Оферта");
    expect(html.match(/data-document-section=/g)?.length).toBeGreaterThanOrEqual(6);
    expect(html).toContain("ИИ не ставит диагноз");
    expect(html).not.toMatch(providerNamePattern);
  });

  it("renders full privacy policy page", () => {
    const html = renderToString(React.createElement(PrivacyPage));

    expect(html).toContain("Политика конфиденциальности");
    expect(html.match(/data-document-section=/g)?.length).toBeGreaterThanOrEqual(6);
    expect(html).toContain("анонимные поисковые события");
    expect(html).toContain("геолокация");
  });
});

describe("AuthPage", () => {
  it("renders login first with a registration hyperlink below the form", () => {
    const html = renderToString(React.createElement(AuthPage));

    expect(html).toContain("Вход");
    expect(html).toContain('name="email"');
    expect(html).toContain('name="password"');
    expect(html).toContain("Нет аккаунта?");
    expect(html).toContain('href="/auth?mode=register"');
    expect(html).not.toContain("person@example.test");
    expect(html).not.toContain("long-password-123");
  });

  it("renders registration mode with privacy and offer links", () => {
    const html = renderToString(React.createElement(AuthFormView, { initialMode: "register" }));

    expect(html).toContain("Регистрация");
    expect(html).toContain('href="/legal/privacy"');
    expect(html).toContain('href="/legal/offer"');
  });

  it("marks the auth route dynamic so /auth?mode=register renders registration", () => {
    const page = readFileSync(resolve(__dirname, "../app/auth/page.tsx"), "utf8");

    expect(page).toContain('export const dynamic = "force-dynamic"');
    expect(page).toContain("use(searchParams)");
  });
});
