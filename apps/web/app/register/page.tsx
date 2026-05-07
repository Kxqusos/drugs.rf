import type { Metadata } from "next";
import { AuthFormView } from "../auth/auth-form";

export const metadata: Metadata = {
  title: "Регистрация | drugs.rf",
  description: "Создание аккаунта drugs.rf."
};

export default function RegisterPage() {
  return (
    <main className="auth-page page-grid">
      <section className="auth-page-copy">
        <span>Регистрация</span>
        <h1>Создайте аккаунт drugs.rf</h1>
        <p>Эта страница сохранена для совместимости. Основной вход находится на /auth.</p>
      </section>
      <AuthFormView initialMode="register" />
    </main>
  );
}
