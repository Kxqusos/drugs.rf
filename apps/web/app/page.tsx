import Link from "next/link";

export default function HomePage() {
  return (
    <main className="home-entry page-grid">
      <section className="home-entry-copy">
        <span className="document-eyebrow">Поиск лекарств</span>
        <h1>Поиск лекарств в ближайших аптеках</h1>
        <p>Основной рабочий экран сервиса находится на отдельной странице поиска.</p>
        <Link className="primary-button interactive-lift" href="/search">
          Перейти к поиску
        </Link>
      </section>
    </main>
  );
}
