import type { Metadata } from "next";
import { use } from "react";
import { AuthFormView, AuthMode } from "./auth-form";

type AuthPageProps = {
  searchParams?: {
    mode?: string;
  } | Promise<{ mode?: string }>;
};

export const metadata: Metadata = {
  title: "Вход и регистрация | drugs.rf",
  description: "Войдите или создайте аккаунт drugs.rf."
};

export const dynamic = "force-dynamic";

export default function AuthPage({ searchParams }: AuthPageProps = {}) {
  const resolvedSearchParams = searchParams && "then" in searchParams ? use(searchParams) : searchParams;
  const initialMode: AuthMode = resolvedSearchParams?.mode === "register" ? "register" : "login";

  return (
    <main className="auth-page page-grid">
      <section className="auth-page-copy">
        <span>Личный кабинет</span>
        <h1>Безопасный доступ к поиску лекарств</h1>
        <p>Аккаунт нужен для персональной корзины, маршрутов, лимитов поиска и подписок.</p>
      </section>
      <AuthFormView initialMode={initialMode} />
    </main>
  );
}
