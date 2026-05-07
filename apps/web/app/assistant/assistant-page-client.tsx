"use client";

import { Send, Sparkles } from "lucide-react";
import Link from "next/link";
import { FormEvent, useState } from "react";

const defaultSuggestions = [
  { label: "Искать Цетрин", query: "цетрин" },
  { label: "Искать Парацетамол", query: "парацетамол" },
  { label: "Искать Смекту", query: "смекта" }
];

export default function AssistantPageClient() {
  const [message, setMessage] = useState("Что можно искать при аллергии?");
  const [reply, setReply] = useState("Опишите симптом или категорию, а ИИ предложит безопасные названия для поиска.");

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setReply("ИИ может предложить названия для поиска, но не назначает лечение. Проверьте препарат и обратитесь к специалисту при сомнениях.");
  }

  return (
    <section className="assistant-workspace">
      <form className="assistant-chat" onSubmit={onSubmit} aria-label="Чат с ИИ-помощником">
        <label htmlFor="assistant-message">Сообщение ИИ-помощнику</label>
        <div className="assistant-input-row">
          <input
            id="assistant-message"
            name="assistant_message"
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            autoComplete="off"
            inputMode="text"
            spellCheck="true"
          />
          <button type="submit">
            <Send aria-hidden="true" size={18} />
            Отправить
          </button>
        </div>
      </form>

      <article className="assistant-answer">
        <Sparkles aria-hidden="true" size={22} />
        <div>
          <strong>Ответ появится здесь</strong>
          <p>{reply}</p>
        </div>
      </article>

      <section className="assistant-suggestions" aria-label="Предложенные поисковые запросы">
        <h2>Быстрый переход в поиск</h2>
        <div>
          {defaultSuggestions.map((suggestion) => (
            <Link className="interactive-lift" href={`/search?q=${encodeURIComponent(suggestion.query)}`} key={suggestion.query}>
              {suggestion.label}
            </Link>
          ))}
        </div>
      </section>
    </section>
  );
}
