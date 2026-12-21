/**
 * Which pieces of a PDF page to highlight for a citation (stage 8).
 *
 * pdf.js draws the page's text as many small invisible <span>s on top of the image (the "text
 * layer"). The citation brings an excerpt of the chunk. A span is highlighted when its text is
 * part of the excerpt, comparing without accents, case or extra spaces. Very short spans ("a",
 * "de") are skipped: they appear everywhere and would light up the whole page.
 */

const MIN_CHARS = 4;

export function normalizeForMatch(text: string): string {
  return text
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase()
    .replace(/[\s­]+/g, " ")
    .trim();
}

/** Builds the test once per excerpt; call it for each span of the page. */
export function excerptMatcher(excerpt: string): (spanText: string) => boolean {
  // The excerpt ends with "…" when it was cut: that character is not in the document.
  const target = normalizeForMatch(excerpt.replace(/…$/, ""));
  return (spanText: string) => {
    const piece = normalizeForMatch(spanText);
    return piece.length >= MIN_CHARS && target.includes(piece);
  };
}

/**
 * A chunk can span two pages, and the excerpt is the sentence that backs the answer, not the
 * start of the chunk: it may be on the second page. Given the text pieces of each page of the
 * chunk, the page where the most excerpt text is found (null if it is on none).
 */
export function citedPage(pages: { number: number; texts: string[] }[], excerpt: string): number | null {
  const matches = excerptMatcher(excerpt);
  let best: { number: number; chars: number } | null = null;
  for (const page of pages) {
    const chars = page.texts.filter(matches).reduce((sum, text) => sum + normalizeForMatch(text).length, 0);
    if (chars > 0 && (!best || chars > best.chars)) best = { number: page.number, chars };
  }
  return best?.number ?? null;
}
