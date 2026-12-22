"""The excerpt of a citation: the sentences of the chunk that back the answer, not its start."""

from app.modules.knowledge.domain.excerpt import cited_excerpt, sentences_citing

# The real chunk of the report (Ley 27.555, pages 1-2), shortened: the answer cites article 5,
# which sits near the end, after article 102 bis.
CHUNK = (
    "Del Contrato de Teletrabajo\n\n"
    "Artículo 102 bis: Concepto. Habrá contrato de teletrabajo cuando la realización de actos, "
    "ejecución de obras o prestación de servicios sea efectuada total o parcialmente en el "
    "domicilio de la persona que trabaja, mediante la utilización de tecnologías de la "
    "información y comunicación.\n\n"
    "Artículo 4°- Jornada laboral. La jornada laboral debe ser pactada previamente por escrito "
    "en el contrato de trabajo.\n\n"
    "Artículo 5°- Derecho a la desconexión digital. La persona que trabaja bajo la modalidad de "
    "teletrabajo tendrá derecho a no ser contactada y a desconectarse de los dispositivos "
    "digitales y/o tecnologías de la información y comunicación, fuera de su jornada laboral y "
    "durante los períodos de licencias. No podrá ser sancionada por hacer uso de este derecho.\n\n"
    "El empleador no podrá exigir a la persona que trabaja la realización de tareas fuera de la "
    "jornada laboral."
)
ANSWER = (
    "Sí, según el artículo 5°, la persona que trabaja bajo la modalidad de teletrabajo tendrá "
    "derecho a no ser contactada y a desconectarse de los dispositivos digitales fuera de su "
    "jornada laboral y durante los períodos de licencias [1]."
)


def test_the_excerpt_is_the_sentence_the_answer_relies_on_not_the_start_of_the_chunk() -> None:
    text = cited_excerpt(CHUNK, sentences_citing(ANSWER, 1))
    assert "desconectarse de los dispositivos digitales" in text
    assert "102 bis" not in text


def test_a_short_article_heading_right_before_the_sentence_comes_along() -> None:
    text = cited_excerpt(CHUNK, sentences_citing(ANSWER, 1))
    assert text.startswith("Artículo 5°- Derecho a la desconexión digital. La persona que trabaja")


def test_it_stays_within_the_limit() -> None:
    text = cited_excerpt(CHUNK, sentences_citing(ANSWER, 1), limit=120)
    assert len(text) <= 121  # plus the "…"
    assert text.endswith("…")


def test_accents_and_word_endings_do_not_matter() -> None:
    chunk = "El preaviso es de un mes. Las vacaciones se otorgan entre octubre y abril."
    text = cited_excerpt(chunk, ["Las vacaciones deben otorgarse entre octubre y abril [2]."])
    assert text == "Las vacaciones se otorgan entre octubre y abril."


def test_without_any_word_in_common_it_falls_back_to_the_start_of_the_chunk() -> None:
    chunk = "Primera oración del fragmento. Segunda oración."
    assert (
        cited_excerpt(chunk, ["Nada que ver [1]."])
        == "Primera oración del fragmento. Segunda oración."
    )


def test_only_the_sentences_with_that_marker_are_used() -> None:
    answer = "El preaviso es de un mes [1]. Las vacaciones duran 14 días [2]. Y algo más [1][2]."
    assert sentences_citing(answer, 2) == ["Las vacaciones duran 14 días", "Y algo más"]


def test_without_the_marker_in_the_answer_the_whole_answer_is_used() -> None:
    assert sentences_citing("Una respuesta sin marcas.", 1) == ["Una respuesta sin marcas."]
