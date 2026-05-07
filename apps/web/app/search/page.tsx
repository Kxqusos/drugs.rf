import type { Metadata } from "next";
import SearchPageClient from "./search-page-client";

type SearchPageProps = {
  searchParams?: {
    q?: string;
  };
};

export const metadata: Metadata = {
  title: "Поиск лекарств | drugs.rf",
  description: "Поиск лекарств в ближайших аптеках."
};

export default function SearchPage({ searchParams }: SearchPageProps = {}) {
  const query = typeof searchParams?.q === "string" && searchParams.q.trim().length > 0 ? searchParams.q.trim() : "цетрин";

  return <SearchPageClient initialQuery={query} yandexApiKey={process.env.YANDEX_API_KEY} />;
}
