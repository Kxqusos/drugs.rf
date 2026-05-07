import type { Metadata } from "next";
import Link from "next/link";
import AssistantPageClient from "./assistant-page-client";

export const metadata: Metadata = {
  title: "ИИ-помощник | drugs.rf",
  description: "ИИ-помощник подсказывает безопасные названия препаратов для поиска."
};

export default function AssistantPage() {
  return (
    <main className="assistant-page page-grid">
      <section className="assistant-hero">
        <span className="document-eyebrow">ИИ-помощник</span>
        <h1>ИИ-помощник для уточнения поискового запроса</h1>
        <p>
          Не ставит диагноз, не назначает лечение и не заменяет врача. Помогает подобрать низкорисковые или
          безрецептурные названия, чтобы быстро перейти к поиску в аптеках.
        </p>
        <Link className="secondary-button interactive-lift" href="/subscriptions">
          Посмотреть подписки
        </Link>
      </section>

      <AssistantPageClient />

      <section className="assistant-quota">
        <h2>Лимит ИИ</h2>
        <p>В бесплатном режиме ИИ-подсказки ограничены. Plus и Premium открывают дневной лимит для чата и быстрых переходов в поиск.</p>
        <Link className="primary-button interactive-lift" href="/subscriptions">
          Оформить подписку
        </Link>
      </section>

      <section className="assistant-safety">
        <h2>Границы ответа</h2>
        <p>При тревожных симптомах, беременности, хронических заболеваниях или приеме рецептурных препаратов обратитесь к врачу.</p>
      </section>
    </main>
  );
}
