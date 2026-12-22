"""The excerpt of a citation: the sentences of the chunk that back the answer (key piece).

A chunk is a few paragraphs (up to ~450 tokens) and can span two pages. Showing its first 300
characters as "Fragmento citado" often shows something else: in Ley 27.555 the chunk starts with
article 102 bis, while the answer relies on article 5, near its end. So the excerpt is chosen:

1. Take the sentences of the answer that carry the marker, [1] for citation 1.
2. Cut the chunk into sentences and score every window of 1 or 2 consecutive sentences by how
   many words of those answer sentences it contains. Words are compared without accents, case or
   endings (only their first letters: "desconectarse" and "desconexión" count as the same), and
   very common words ("que", "los", "para"...) do not count.
3. The window with the most words wins; on a tie, the shorter one, then the earlier one. A short
   heading such as "Artículo 5°- Derecho a la desconexión digital." comes along when it adds words.
4. No word in common (a paraphrase too free): the start of the chunk, as before.

The viewer of the PDF highlights exactly this text, so the highlight follows the same choice.
"""

import re
import unicodedata
from collections.abc import Sequence

EXCERPT_CHARS = 400
_STEM_CHARS = 5
_MARKERS = re.compile(r"\s*\[\s*\d{1,3}(?:\s*,\s*\d{1,3})*\s*\]")
# A sentence ends with . ! ? … (and maybe a closing quote) before space and an uppercase start.
_SENTENCE_END = re.compile(r"(?<=[.!?…:])\s+(?=[\"«(¿¡]?[A-ZÁÉÍÓÚÑ0-9])")
# A blank line starts a new paragraph, unless the next line goes on in lowercase (a page break
# in the middle of a sentence: "el soporte necesario para el\n\ndesempeño de las tareas").
_PARAGRAPH = re.compile(r"\n\s*\n(?=\s*[\"«(¿¡]?[A-ZÁÉÍÓÚÑ0-9])")
_WORD = re.compile(r"\w+")
# Periods that do not end a sentence: "Art. 5", "inc. b", "t. o. 2019".
_ABBREVIATIONS = frozenset(
    [
        "art",
        "arts",
        "inc",
        "incs",
        "sr",
        "sra",
        "dr",
        "dra",
        "lic",
        "ing",
        "nro",
        "núm",
        "num",
        "pág",
        "págs",
        "pag",
        "cap",
        "cía",
        "etc",
        "ej",
        "vs",
        "aprox",
        "dto",
        "av",
        "t",
        "o",
    ]
)
_COMMON = frozenset(
    [
        "que",
        "los",
        "las",
        "del",
        "por",
        "con",
        "una",
        "uno",
        "unos",
        "unas",
        "para",
        "como",
        "sus",
        "este",
        "esta",
        "esto",
        "estos",
        "estas",
        "ese",
        "esa",
        "eso",
        "son",
        "ser",
        "sea",
        "sean",
        "fue",
        "han",
        "hay",
        "mas",
        "sin",
        "sobre",
        "entre",
        "cuando",
        "tambien",
        "pero",
        "puede",
        "podra",
        "debe",
        "deben",
        "segun",
        "cual",
        "cuales",
        "donde",
        "desde",
        "hasta",
        "tiene",
        "tienen",
        "dicho",
        "dicha",
        "otro",
        "otra",
        "todo",
        "toda",
        "todos",
        "todas",
        "cada",
        "muy",
        "sino",
        "porque",
        "ante",
        "bajo",
    ]
)


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _stems(text: str) -> set[str]:
    """The words that matter, cut to their first letters, without accents."""
    words = _WORD.findall(_plain(text))
    return {
        word[:_STEM_CHARS]
        for word in words
        if word.isdigit() or (len(word) >= 3 and word not in _COMMON)
    }


def _sentences(text: str) -> list[str]:
    sentences: list[str] = []
    for paragraph in _PARAGRAPH.split(text):
        paragraph = " ".join(paragraph.split())
        start = 0
        for match in _SENTENCE_END.finditer(paragraph):
            before = paragraph[start : match.start()]
            last_word = before.rsplit(maxsplit=1)[-1] if before.strip() else ""
            if last_word.rstrip(".").lower() in _ABBREVIATIONS:
                continue
            sentences.append(before)
            start = match.end()
        sentences.append(paragraph[start:])
    return [s.strip() for s in sentences if s.strip()]


def shorten(text: str, limit: int = EXCERPT_CHARS) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"


def sentences_citing(answer: str, marker: int) -> list[str]:
    """The sentences of the answer that carry [marker], without the markers.

    Without that marker anywhere (it should not happen), the whole answer.
    """
    pattern = re.compile(rf"\[\s*(?:\d{{1,3}}\s*,\s*)*{marker}(?:\s*,\s*\d{{1,3}})*\s*\]")
    chosen = [
        " ".join(_MARKERS.sub("", sentence).split()).rstrip(" .")
        for sentence in _sentences(answer)
        if pattern.search(sentence)
    ]
    return chosen or [" ".join(answer.split())]


def cited_excerpt(content: str, answer_sentences: Sequence[str], limit: int = EXCERPT_CHARS) -> str:
    wanted = _stems(" ".join(answer_sentences))
    sentences = _sentences(content)
    best: tuple[int, int, int] | None = None  # (score, -sentences, -position): bigger is better
    best_text = ""
    for start in range(len(sentences)):
        for size in (1, 2):
            window = sentences[start : start + size]
            if len(window) < size:
                continue
            text = " ".join(window)
            if size > 1 and len(text) > limit:
                continue  # two sentences are only worth it if they fit whole
            key = (len(_stems(text) & wanted), -size, -start)
            if best is None or key > best:
                best, best_text = key, text
    if best is None or best[0] == 0:
        return shorten(content, limit)
    return shorten(best_text, limit)
