import { describe, expect, it } from "vitest";

import { citedPage, excerptMatcher, normalizeForMatch } from "./highlight";

describe("normalizeForMatch", () => {
  it("ignores accents, case and repeated spaces", () => {
    expect(normalizeForMatch("  Período   de PRUEBA ")).toBe("periodo de prueba");
  });
});

describe("excerptMatcher", () => {
  const matches = excerptMatcher("El contrato de trabajo por tiempo indeterminado se entenderá celebrado a prueba…");

  it("matches the pieces of the page that are in the excerpt", () => {
    expect(matches("se entendera celebrado")).toBe(true);
    expect(matches("Tiempo Indeterminado")).toBe(true);
  });

  it("does not match text that is not in the excerpt", () => {
    expect(matches("período de vacaciones")).toBe(false);
  });

  it("skips very short pieces that would light up the whole page", () => {
    expect(matches("de")).toBe(false);
    expect(matches("   ")).toBe(false);
  });
});

describe("citedPage", () => {
  const excerpt = "La persona que trabaja bajo la modalidad de teletrabajo tendrá derecho a desconectarse.";
  const pages = [
    { number: 1, texts: ["Artículo 102 bis: Concepto. Habrá contrato", "de teletrabajo cuando"] },
    { number: 2, texts: ["La persona que trabaja bajo la", "modalidad de teletrabajo tendrá", "derecho a desconectarse."] },
  ];

  it("finds the page of the chunk where the excerpt is", () => {
    expect(citedPage(pages, excerpt)).toBe(2);
  });

  it("returns null when the excerpt is on none of them", () => {
    expect(citedPage(pages, "Otro texto que no está en ninguna página.")).toBeNull();
  });
});
