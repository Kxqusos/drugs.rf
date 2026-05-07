export type SubscriptionPlanSlug = "free" | "plus" | "premium";
export type CheckoutPlanId = "free" | "tier_1" | "tier_2";

export type SubscriptionPlan = {
  slug: SubscriptionPlanSlug;
  name: "Free" | "Plus" | "Premium";
  price: string;
  summary: string;
  features: string[];
  cta: string;
  highlighted?: boolean;
};

export const subscriptionPlans: SubscriptionPlan[] = [
  {
    slug: "free",
    name: "Free",
    price: "0 ₽",
    summary: "Базовый поиск лекарств для редкого использования.",
    features: ["5 поисков в день", "Ближайшие аптеки", "Просмотр карты", "ИИ недоступен"],
    cta: "Начать бесплатно"
  },
  {
    slug: "plus",
    name: "Plus",
    price: "для регулярного поиска",
    summary: "Больше поиска и доступ к ИИ-помощнику для уточнения названий.",
    features: ["Расширенный дневной лимит", "ИИ-подсказки", "Корзина и маршрут", "История быстрых действий"],
    cta: "Оформить подписку",
    highlighted: true
  },
  {
    slug: "premium",
    name: "Premium",
    price: "для семьи",
    summary: "Максимальные лимиты для частых сценариев и нескольких регулярных запросов.",
    features: ["Повышенный лимит ИИ", "Приоритетные лимиты поиска", "Семейный сценарий", "Больше сохраненных маршрутов"],
    cta: "Оформить подписку"
  }
];

export function getCheckoutPlanId(slug: SubscriptionPlanSlug): CheckoutPlanId {
  if (slug === "plus") {
    return "tier_1";
  }

  if (slug === "premium") {
    return "tier_2";
  }

  return "free";
}
