import type { Metadata } from "next";
import { AuthFormView, AuthMode } from "./auth-form";

type AuthPageProps = {
  searchParams?: {
    mode?: string;
  };
};

export const metadata: Metadata = {
  title: "Вход и регистрация | drugs.rf",
  description: "Войдите или создайте аккаунт drugs.rf."
};

export default function AuthPage({ searchParams }: AuthPageProps = {}) {
  const initialMode: AuthMode = searchParams?.mode === "register" ? "register" : "login";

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
