from app.synthesis_quality import (
    analyze_text_context,
    preprocess_text_for_tts,
    recommend_style,
    recommend_speed,
)


def test_preprocess_expands_abbreviations_and_numbers():
    text = "В 2024 г. было 100 API, рост 15% и 7 кг данных и т.д."
    out = preprocess_text_for_tts(text)

    assert "так далее" in out
    assert "сто" in out
    assert "эй-пи-ай" in out
    assert "пятнадцать процентов" in out
    assert "семь килограмм" in out
    assert "2024" in out  # сложные числа не трогаем


def test_preprocess_normalizes_dialogue_dash():
    out = preprocess_text_for_tts("— Привет! — Как дела?")

    assert "—" not in out
    assert "sil<[250]>" in out
    assert "Привет" in out


def test_recommend_style_respects_voice_capabilities():
    dialogue = analyze_text_context('— Привет! — Как дела?')

    assert recommend_style(dialogue, "lera") == "friendly"
    assert recommend_style(dialogue, "alexander") == "good"
    assert recommend_style(dialogue, "unknown") == "neutral"


def test_recommend_style_question_for_lera():
    context = analyze_text_context("Какой сегодня день?")

    assert recommend_style(context, "lera") == "friendly"
    assert recommend_style(context, "alexander") == "good"


def test_analyze_context_detects_technical_enumeration():
    context = analyze_text_context("1. API принимает JSON; 2. HTTP возвращает статус 200; 3. WAV сохраняется.")

    assert context["is_technical"] is True
    assert context["has_enumeration"] is True


def test_recommend_speed_slows_complex_text():
    context = analyze_text_context("Одно, два, три, четыре, пять, шесть, семь.")

    assert recommend_speed(context, 1.0) == 0.88


def test_recommend_speed_speeds_up_questions():
    context = analyze_text_context("Как дела?")

    assert recommend_speed(context, 1.0) == 1.11


def test_preprocess_adds_soft_pause_after_long_sentence():
    text = (
        "Это длинное предложение, в котором есть несколько частей, дополнительные пояснения, "
        "а также важная информация для демонстрации качества речи. Следующая фраза короче."
    )
    out = preprocess_text_for_tts(text)

    assert "sil<[220]>" in out


def test_preprocess_applies_small_stress_dictionary():
    out = preprocess_text_for_tts("Каталог звонит: договор и торты готовы.")

    assert "Катал+ог" in out
    assert "звон+ит" in out
    assert "догов+ор" in out
    assert "т+орты" in out


def test_stress_dictionary_matches_whole_words_only():
    out = preprocess_text_for_tts("Каталогизация не равна слову каталог.")

    assert "Каталогизация" in out
    assert "катал+ог" in out
