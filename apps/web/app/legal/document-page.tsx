import Link from "next/link";

type DocumentSection = {
  id: string;
  title: string;
  body: string[];
};

type DocumentPageProps = {
  title: string;
  eyebrow: string;
  updatedAt: string;
  summary: string;
  sections: DocumentSection[];
};

const relatedDocuments = [
  { href: "/legal/cookies", label: "Условия cookie" },
  { href: "/legal/offer", label: "Оферта" },
  { href: "/legal/privacy", label: "Политика конфиденциальности" }
];

export default function DocumentPage({ title, eyebrow, updatedAt, summary, sections }: DocumentPageProps) {
  return (
    <main className="document-page">
      <section className="page-grid document-hero">
        <div className="document-hero-copy">
          <span className="document-eyebrow">{eyebrow}</span>
          <h1>{title}</h1>
          <p>{summary}</p>
          <time dateTime={updatedAt}>Обновлено: {formatDate(updatedAt)}</time>
        </div>
      </section>

      <section className="page-grid document-layout" aria-label={title}>
        <aside className="document-toc" aria-label="Разделы документа">
          <strong>Содержание</strong>
          {sections.map((section) => (
            <a href={`#${section.id}`} key={section.id}>
              {section.title}
            </a>
          ))}
        </aside>

        <div className="document-sections">
          {sections.map((section) => (
            <section className="document-section" data-document-section={section.id} id={section.id} key={section.id}>
              <h2>{section.title}</h2>
              {section.body.map((paragraph) => (
                <p key={paragraph}>{paragraph}</p>
              ))}
            </section>
          ))}

          <section className="document-related" aria-label="Связанные документы">
            <h2>Связанные документы</h2>
            <div>
              {relatedDocuments.map((document) => (
                <Link className="interactive-lift" href={document.href} key={document.href}>
                  {document.label}
                </Link>
              ))}
            </div>
          </section>
        </div>
      </section>
    </main>
  );
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("ru-RU", {
    day: "2-digit",
    month: "long",
    year: "numeric"
  }).format(new Date(value));
}
