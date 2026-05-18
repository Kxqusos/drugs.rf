import type { Metadata } from "next";
import Link from "next/link";
import { use } from "react";
import { ArrowLeft, CheckCircle2, ShieldCheck } from "lucide-react";
import { CheckoutPlanId, getCheckoutPlanId, subscriptionPlans } from "../subscription-plans";

type CheckoutPageProps = {
  searchParams?: {
    plan?: string;
  } | Promise<{ plan?: string }>;
};

export const metadata: Metadata = {
  title: "Оформление подписки | drugs.rf",
  description: "Подтверждение выбранного тарифа drugs.rf."
};

const paidPlans = subscriptionPlans.filter((plan) => plan.slug !== "free");

function findPlan(planId?: string) {
  return paidPlans.find((plan) => getCheckoutPlanId(plan.slug) === planId) ?? paidPlans[0];
}

export default function SubscriptionCheckoutPage({ searchParams }: CheckoutPageProps = {}) {
  const resolvedSearchParams = searchParams && "then" in searchParams ? use(searchParams) : searchParams;
  const selectedPlan = findPlan(resolvedSearchParams?.plan as CheckoutPlanId | undefined);

  return (
    <main className="subscriptions-page checkout-page">
      <section className="page-grid checkout-hero">
        <div className="checkout-copy">
          <Link className="auth-inline-link" href="/subscriptions">
            <ArrowLeft aria-hidden="true" size={18} />
            Вернуться к тарифам
          </Link>
          <span className="document-eyebrow">Оформление подписки</span>
          <h1>Подписка {selectedPlan.name}</h1>
          <p>{selectedPlan.summary}</p>
        </div>

        <article className="plan-card checkout-card">
          <div className="plan-card-heading">
            <span>{selectedPlan.name}</span>
            <ShieldCheck aria-hidden="true" size={21} />
          </div>
          <strong>{selectedPlan.price}</strong>
          <ul>
            {selectedPlan.features.map((feature) => (
              <li key={feature}>
                <CheckCircle2 aria-hidden="true" size={17} />
                {feature}
              </li>
            ))}
          </ul>
          <Link className="primary-button" href="/auth">
            Подтвердить подписку
          </Link>
          <p className="flow-message">После входа сервис откроет защищенный платежный сценарий без раскрытия данных карты drugs.rf.</p>
        </article>
      </section>
    </main>
  );
}
