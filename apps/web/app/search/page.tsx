import type { Metadata } from "next";
import { use } from "react";
import SearchPageClient from "./search-page-client";

type SearchPageProps = {
  searchParams?: {
    q?: string;
  } | Promise<{ q?: string }>;
};

export const metadata: Metadata = {
  title: "Поиск лекарств | drugs.rf",
  description: "Поиск лекарств в ближайших аптеках."
};

export const dynamic = "force-dynamic";

export default function SearchPage({ searchParams }: SearchPageProps = {}) {
  const resolvedSearchParams = searchParams && "then" in searchParams ? use(searchParams) : searchParams;
  const query =
    typeof resolvedSearchParams?.q === "string" && resolvedSearchParams.q.trim().length > 0 ? resolvedSearchParams.q.trim() : "цетрин";

  return <SearchPageClient initialQuery={query} yandexApiKey={process.env.YANDEX_API_KEY} />;
}
