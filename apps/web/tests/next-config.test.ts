import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const repoRoot = resolve(__dirname, "../../..");

function read(relativePath: string) {
  return readFileSync(resolve(repoRoot, relativePath), "utf8");
}

describe("Yandex API key environment", () => {
  it("documents exactly one Yandex API key variable", () => {
    const env = read(".env.example");

    expect(env).toContain("YANDEX_API_KEY=replace_me");
    expect(env).not.toContain("NEXT_PUBLIC_YANDEX_MAPS_JS_API_KEY");
    expect(env).not.toContain("YANDEX_MAPS_API_KEY");
    expect(env.match(/YANDEX_.*API_KEY/g)).toEqual(["YANDEX_API_KEY"]);
  });

  it("uses the single Yandex API key in compose and env docs", () => {
    const compose = read("docker-compose.yml");
    const docs = read("docs/env.md");

    expect(compose).toContain("YANDEX_API_KEY: ${YANDEX_API_KEY:?required}");
    expect(compose).not.toContain("YANDEX_MAPS_API_KEY");
    expect(docs).toContain("YANDEX_API_KEY");
    expect(docs).not.toContain("YANDEX_MAPS_*");
  });
});
