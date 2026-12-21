import json
import re
import unicodedata
from functools import cache, lru_cache


MIN_WORDS = 50
METHOD = "english-v1"
WORD = re.compile(r"[^\W\d_]+(?:[’'-][^\W\d_]+)*")
PASSIVE = {"nsubjpass", "csubjpass", "auxpass", "nsubj:pass", "csubj:pass", "aux:pass"}
READABILITY_METRICS = ("flesch_kincaid_grade", "gunning_fog", "passive_voice_rate", "syllables_per_word",
                      "flesch_reading_ease")


@cache
def english_parser():
    import en_core_web_sm

    return en_core_web_sm.load(exclude=["ner"])


@cache
def pronunciation_resources():
    import cmudict
    from nltk.tokenize import SyllableTokenizer

    return cmudict.dict(), SyllableTokenizer()


@lru_cache(maxsize=32768)
def syllables(word):
    dictionary, tokenizer = pronunciation_resources()
    if variants := dictionary.get(word):
        return sum(phone[-1].isdigit() for phone in variants[0]), False
    if "-" in word:
        parts = [syllables(part) for part in word.split("-")]
        return sum(count for count, _ in parts), any(estimated for _, estimated in parts)
    ascii_word = unicodedata.normalize("NFKD", word).encode("ascii", errors="ignore").decode()
    letters = re.sub(r"[^a-z]", "", ascii_word)
    return max(1, len(tokenizer.tokenize(letters)) if letters else 0), True


def is_complex(word, count, token):
    if count < 3 or (token is not None and token.pos_ == "PROPN"):
        return False
    if "-" in word and all(syllables(part)[0] < 3 for part in word.split("-")):
        return False
    if token is not None and word.endswith(("ed", "es", "ing")):
        lemma = token.lemma_.lower()
        if lemma != word and WORD.fullmatch(lemma) and syllables(lemma)[0] < 3:
            return False
    return True


def readability(text, language, main_word_count):
    result = {"status": "missing_text", "method": METHOD}
    if not (text or "").strip():
        return result
    if (language or "").strip().lower().split("-")[0] != "en":
        return result | {"status": "unsupported_language"}
    if main_word_count is not None and main_word_count < MIN_WORDS:
        return result | {"status": "too_short"}
    if main_word_count is None and len(WORD.findall(text)) < MIN_WORDS:
        return result | {"status": "too_short"}

    parser = english_parser()
    if len(text) > parser.max_length:
        return result | {"status": "text_too_long"}
    doc = parser(text)
    words = sentences = passive = total_syllables = complex_words = estimated_words = 0
    for sentence in doc.sents:
        matches = list(WORD.finditer(sentence.text))
        if not matches:
            continue
        sentences += 1
        passive += any(token.dep_ in PASSIVE for token in sentence)
        tokens = {token.idx: token for token in sentence}
        for match in matches:
            word = match.group().lower().replace("’", "'")
            count, estimated = syllables(word)
            words += 1
            total_syllables += count
            estimated_words += estimated
            complex_words += is_complex(word, count, tokens.get(sentence.start_char + match.start()))
    if not words:
        return result | {"status": "no_words"}

    average_length = words / sentences
    density = total_syllables / words
    return {
        "status": "ok", "method": METHOD, "model": f"{parser.meta['name']}-{parser.meta['version']}",
        "words": words, "sentences": sentences, "syllables": total_syllables, "complex_words": complex_words,
        "estimated_words": estimated_words, "passive_sentences": passive, "passive_voice_rate": passive / sentences,
        "syllables_per_word": density, "flesch_kincaid_grade": 0.39 * average_length + 11.8 * density - 15.59,
        "gunning_fog": 0.4 * (average_length + 100 * complex_words / words),
        "flesch_reading_ease": 206.835 - 1.015 * average_length - 84.6 * density,
    }


def backfill(db, run_id=None, force=False):
    pending_result = "(readability_json IS NULL OR json_extract(readability_json, '$.status') = 'unavailable')"
    query = ("SELECT run_id, requested_url, captured_at, main_text, language, main_word_count FROM captures "
             f"WHERE status = 'ok' AND (? IS NULL OR run_id = ?) AND (? OR {pending_result})")
    pending = db.execute(query, (run_id, run_id, force)).fetchall()
    processed = {}
    for row in pending:
        result = readability(row["main_text"], row["language"], row["main_word_count"])
        saved = db.execute(
            "UPDATE captures SET readability_json=? WHERE run_id=? AND requested_url=? AND captured_at=? "
            f"AND (? OR {pending_result})",
            (json.dumps(result), row["run_id"], row["requested_url"], row["captured_at"], force),
        )
        if saved.rowcount:
            processed[result["status"]] = processed.get(result["status"], 0) + 1
    return processed
