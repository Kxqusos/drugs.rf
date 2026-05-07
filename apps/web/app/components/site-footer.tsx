import { FileText, Mail, MapPin } from "lucide-react";
import Link from "next/link";

const serviceLinks = [
  { href: "/search", label: "Поиск лекарств" },
  { href: "/assistant", label: "ИИ-помощник" },
  { href: "/subscriptions", label: "Подписки" },
  { href: "/auth", label: "Аккаунт" }
];

const documentLinks = [
  { href: "/legal/cookies", label: "Условия cookie" },
  { href: "/legal/offer", label: "Оферта" },
  { href: "/legal/privacy", label: "Политика конфиденциальности" }
];

export default function SiteFooter() {
  return (
    <footer className="site-footer" aria-label="Подвал сайта">
      <div className="page-grid site-footer-grid">
        <section className="site-footer-brand" aria-label="О сервисе">
          <strong>drugs.rf</strong>
          <p>Поиск лекарств, ближайшие аптеки, корзина и маршрут до выбранного предложения.</p>
        </section>

        <nav className="site-footer-links" aria-label="Сервис">
          <strong>
            <MapPin aria-hidden="true" size={17} />
            Сервис
          </strong>
          {serviceLinks.map((link) => (
            <Link href={link.href} key={link.href}>
              {link.label}
            </Link>
          ))}
        </nav>

        <nav className="site-footer-links" aria-label="Документы">
          <strong>
            <FileText aria-hidden="true" size={17} />
            Документы
          </strong>
          {documentLinks.map((link) => (
            <Link href={link.href} key={link.href}>
              {link.label}
            </Link>
          ))}
        </nav>

        <address className="site-footer-links">
          <strong>
            <Mail aria-hidden="true" size={17} />
            Контакты
          </strong>
          <a href="mailto:support@drugs-rf.local">support@drugs-rf.local</a>
          <span>Поддержка по аккаунту, подписке и работе сервиса.</span>
        </address>
      </div>
    </footer>
  );
}
