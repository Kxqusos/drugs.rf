import React from "react";
import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";

import HomePage from "../app/page";

describe("HomePage", () => {
  it("renders search-first pharmacy UI with AI assistant and nearby pharmacies", () => {
    const html = renderToString(React.createElement(HomePage));

    expect(html).toContain("Найдите лекарство рядом");
    expect(html).toContain("Ваш ИИ-помощник");
    expect(html).toContain("Быстрые категории");
    expect(html).toContain("Аптеки рядом");
    expect(html).toContain("Аптека №1");
    expect(html).toContain("Спросить ИИ");
  });

  it("renders first-visit legal consent, auth agreements, locked AI quota, and YooKassa checkout entry", () => {
    const html = renderToString(React.createElement(HomePage));

    expect(html).toContain("Политика cookie");
    expect(html).toContain("Политика конфиденциальности");
    expect(html).toContain("Пользовательское соглашение");
    expect(html).toContain("Бесплатно: 5 поисков в день");
    expect(html).toContain("ИИ доступен после оплаты");
    expect(html).toContain("Подключить AI через YooKassa");
  });
});
