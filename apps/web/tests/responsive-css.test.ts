import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(__dirname, "../app/globals.css"), "utf8");

describe("responsive CSS contract", () => {
  it("defines the shared page grid, required breakpoints, and reduced-motion handling", () => {
    expect(css).toContain("--page-grid-max");
    expect(css).toContain("--page-gutter");
    expect(css).toContain("--page-columns");
    expect(css).toContain(".page-grid");
    expect(css).toContain("@media (min-width: 2400px)");
    expect(css).toContain("@media (max-width: 1366px)");
    expect(css).toContain("@media (max-width: 1200px)");
    expect(css).toContain("@media (max-width: 1024px)");
    expect(css).toContain("@media (max-width: 880px)");
    expect(css).toContain("@media (max-width: 767px)");
    expect(css).toContain("@media (prefers-reduced-motion: reduce)");
  });

  it("uses one interaction motion class for hover, focus, and active states", () => {
    expect(css).toContain(".interactive-lift:hover");
    expect(css).toContain(".interactive-lift:focus-visible");
    expect(css).toContain(".interactive-lift:active");
    expect(css).toContain(".page-transition");
    expect(css).toContain(".skeleton-line");
    expect(css).toContain(".page-loading-mark");
  });
});
