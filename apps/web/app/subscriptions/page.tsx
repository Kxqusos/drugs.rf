import type { Metadata } from "next";
import Link from "next/link";
import { Check, Sparkles } from "lucide-react";
import { getCheckoutPlanId, subscriptionPlans } from "./subscription-plans";

export const metadata: Metadata = {
  title: "Подписки | drugs.rf",
  description: "Тарифы Free, Plus и Premium для поиска лекарств и ИИ-помощника."
};

export default function SubscriptionsPage() {
  return (
    <main className="subscriptions-page">
      <section className="page-grid subscriptions-hero">
        <div className="subscriptions-hero-copy">
          <span className="document-eyebrow">Подписки</span>
          <h1>Выберите тариф под частоту поиска</h1>
          <p>Free подходит для проверки редких запросов. Plus и Premium открывают больше лимитов и ИИ-помощника.</p>
        </div>
      </section>

      <section className="page-grid plan-grid" aria-label="Тарифы">
        {subscriptionPlans.map((plan) => (
          <article className={`plan-card interactive-lift${plan.highlighted ? " highlighted" : ""}`} key={plan.slug}>
            <div className="plan-card-heading">
              <span>{plan.name}</span>
              {plan.highlighted ? <Sparkles aria-hidden="true" size={20} /> : null}
            </div>
            <strong>{plan.price}</strong>
            <p>{plan.summary}</p>
            <ul>
              {plan.features.map((feature) => (
                <li key={feature}>
                  <Check aria-hidden="true" size={17} />
                  {feature}
                </li>
              ))}
            </ul>
            <Link className="primary-button" href={plan.slug === "free" ? "/search" : `/subscriptions/checkout?plan=${getCheckoutPlanId(plan.slug)}`}>
              {plan.cta}
            </Link>
          </article>
        ))}
      </section>

      <section className="page-grid subscription-notes">
        <div>
          <h2>Что входит в подписку</h2>
          <p>Подписка управляет лимитами поиска и ИИ. Оплата выполняется на защищенной странице платежного сценария сервиса.</p>
        </div>
      </section>
    </main>
  );
}
