import { Bot, CreditCard, LogIn, Search, ShieldCheck } from "lucide-react";
import Link from "next/link";

const primaryLinks = [
  { href: "/search", label: "Поиск", icon: Search },
  { href: "/assistant", label: "ИИ", icon: Bot },
  { href: "/subscriptions", label: "Подписки", icon: CreditCard }
];

export default function SiteHeader() {
  return (
    <header className="site-header">
      <nav className="page-grid site-header-grid" aria-label="Основная навигация">
        <Link className="site-brand" href="/search" aria-label="drugs.rf - поиск лекарств">
          <span className="site-brand-mark" aria-hidden="true">
            <ShieldCheck size={22} />
          </span>
          <span>
            <strong>drugs.rf</strong>
            <small>аптеки рядом</small>
          </span>
        </Link>

        <div className="site-nav-links">
          {primaryLinks.map(({ href, label, icon: Icon }) => (
            <Link className="site-nav-link interactive-lift" href={href} key={href}>
              <Icon aria-hidden="true" size={18} />
              <span>{label}</span>
            </Link>
          ))}
        </div>

        <Link className="site-auth-link interactive-lift" href="/auth">
          <LogIn aria-hidden="true" size={18} />
          <span>Войти</span>
        </Link>
      </nav>
    </header>
  );
}
