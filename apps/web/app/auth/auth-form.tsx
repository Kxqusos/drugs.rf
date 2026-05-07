"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { loginUser, registerUser, verifyEmail } from "../flow-model";

export type AuthMode = "login" | "register" | "verify-email";

type AuthFormViewProps = {
  initialMode?: AuthMode;
};

export function AuthFormView({ initialMode = "login" }: AuthFormViewProps) {
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [legalAccepted, setLegalAccepted] = useState(false);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setMessage("");

    try {
      if (mode === "login") {
        await loginUser(fetch, email, password);
        setMessage("Вход выполнен.");
      } else if (mode === "register") {
        await registerUser(fetch, email, password, legalAccepted, legalAccepted);
        setMode("verify-email");
        setMessage("Код подтверждения отправлен на email.");
      } else {
        await verifyEmail(fetch, email, code);
        setMessage("Email подтвержден. Аккаунт активен.");
      }
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Не удалось выполнить действие. Попробуйте позже.");
    } finally {
      setLoading(false);
    }
  }

  const isLogin = mode === "login";
  const isRegister = mode === "register";
  const isVerification = mode === "verify-email";

  return (
    <section className="auth-card" aria-label="Вход и регистрация">
      <div className="auth-heading">
        <span>{isLogin ? "Аккаунт" : isRegister ? "Новый аккаунт" : "Подтверждение"}</span>
        <h1>{isLogin ? "Вход" : isRegister ? "Регистрация" : "Подтверждение email"}</h1>
        <p>
          {isLogin
            ? "Войдите, чтобы искать лекарства рядом, сохранять корзину и строить маршруты."
            : isRegister
              ? "Создайте аккаунт и подтвердите email перед использованием персональных функций."
              : "Введите код из письма, чтобы завершить регистрацию."}
        </p>
      </div>

      <form className="auth-form auth-page-form" onSubmit={onSubmit} aria-busy={loading}>
        {message ? (
          <p className="flow-message" role="status">
            {message}
          </p>
        ) : null}

        <label htmlFor="auth-email">
          Email
          <input
            id="auth-email"
            name="email"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            autoComplete="email"
            inputMode="email"
            spellCheck="false"
            required
          />
        </label>

        {!isVerification ? (
          <label htmlFor="auth-password">
            Пароль
            <input
              id="auth-password"
              name="password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete={isLogin ? "current-password" : "new-password"}
              required
            />
          </label>
        ) : (
          <label htmlFor="auth-code">
            Код подтверждения
            <input
              id="auth-code"
              name="code"
              type="text"
              value={code}
              onChange={(event) => setCode(event.target.value)}
              autoComplete="one-time-code"
              inputMode="numeric"
              required
            />
          </label>
        )}

        {isRegister ? (
          <label className="legal-consent" htmlFor="auth-legal">
            <input
              id="auth-legal"
              name="legal_documents_accepted"
              type="checkbox"
              checked={legalAccepted}
              onChange={(event) => setLegalAccepted(event.target.checked)}
              required
            />
            <span>
              Принимаю <Link href="/legal/privacy">политику конфиденциальности</Link> и{" "}
              <Link href="/legal/offer">оферту</Link>.
            </span>
          </label>
        ) : null}

        <button type="submit" disabled={loading}>
          {loading ? "Проверяем..." : isLogin ? "Войти" : isRegister ? "Зарегистрироваться" : "Подтвердить email"}
        </button>
      </form>

      {isLogin ? (
        <p className="auth-mode-link">
          Нет аккаунта? <Link href="/auth?mode=register">Зарегистрироваться</Link>
        </p>
      ) : (
        <p className="auth-mode-link">
          Уже есть аккаунт?{" "}
          <button type="button" onClick={() => setMode("login")}>
            Войти
          </button>
        </p>
      )}
    </section>
  );
}
