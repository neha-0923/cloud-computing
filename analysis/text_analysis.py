"""COMM034 Task A1: three analyses of a plain-text file.

Each public analysis takes the name of a text file:

    word_frequency("samples/Emma.txt")
    sentence_start_words("samples/Emma.txt")
    sentence_length_distribution("samples/Emma.txt")

analyse_text() runs any combination on text already in memory, so a cloud
function can read and clean an uploaded file once.
"""

import re
import statistics
from collections import Counter

from .stopwords import STOP_WORDS

TOP_WORDS = 50
TOP_SENTENCE_STARTS = 30

# --- Cleaning -------------------------------------------------------------

GUTENBERG_START = re.compile(r"\*\*\* ?START OF (?:THE|THIS) PROJECT GUTENBERG[^\n]*\n")
GUTENBERG_END = re.compile(r"\*\*\* ?END OF (?:THE|THIS) PROJECT GUTENBERG")
ILLUSTRATION = re.compile(r"\[Illustration[^\[\]]*(?:\[[^\[\]]*\][^\[\]]*)*\]")
PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
# "CHAPTER IV." or "Volume 2" alone on the first line of a paragraph.
HEADING = re.compile(
    r"\s*(?:CHAPTER|Chapter|VOLUME|Volume|PART|Part|BOOK|Book)\s+"
    r"(?:[IVXLC]+|\d+)[.:\]]*[ \t]*(?:\n|$)"
)

# --- Sentences ------------------------------------------------------------

# These are nearly always followed by a name, so their full stop does not
# end a sentence.
TITLE_ABBREVIATION = re.compile(
    r"\b(Mr|Mrs|Ms|Dr|St|Messrs|Mme|Mlle|Capt|Col|Gen|Lieut|Sgt|Rev|Prof|Hon)\."
)
DOTTED_ACRONYM = re.compile(r"\b(?:[A-Z]\.){2,}")  # M.D., U.S.A.
# "J. Smith". "I" is left out because "It was I. He left." is two sentences.
INITIAL = re.compile(r"\b([A-HJ-Z])\.(?=\s+[A-Z])")
SENTENCE_END = re.compile(
    r"[.!?…]+[”’\"')\]]*\s+(?=[“‘\"'(\[—]*[A-ZÀ-ÖØ-Þ0-9])"
)

# --- Words ----------------------------------------------------------------

# Letters, with apostrophes or single hyphens allowed inside: o'clock, to-day.
WORD = re.compile(r"[^\W\d_]+(?:['-][^\W\d_]+)*")
CONTRACTION = re.compile(r"'(?:s|ll|ve|re|d|m)$")
IRREGULAR_NEGATIVES = {"won't": "will", "can't": "can", "shan't": "shall", "ain't": "ain't"}


def decode_text(data: bytes) -> str:
    """Decode uploaded bytes, rejecting anything that is not plain text."""
    if b"\x00" in data:
        raise ValueError("The file is not plain text.")
    try:
        return data.decode("utf-8-sig")  # also removes a byte-order mark
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def clean_text(text: str) -> str:
    """Remove material that is not the author's prose."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    start = GUTENBERG_START.search(text)
    if start:
        text = text[start.end():]
    end = GUTENBERG_END.search(text)
    if end:
        text = text[:end.start()]
    text = ILLUSTRATION.sub("\n\n", text)
    text = text.replace("_", "")  # Gutenberg marks italics as _word_
    paragraphs = PARAGRAPH_BREAK.split(text)
    return "\n\n".join(p for p in paragraphs if p.strip() and not HEADING.match(p))


def split_sentences(cleaned: str) -> list[str]:
    """Split at sentence punctuation and at blank lines."""
    cleaned = TITLE_ABBREVIATION.sub(r"\1", cleaned)
    cleaned = DOTTED_ACRONYM.sub(lambda m: m.group().replace(".", ""), cleaned)
    cleaned = INITIAL.sub(r"\1", cleaned)
    return [
        sentence
        for paragraph in PARAGRAPH_BREAK.split(cleaned)
        for sentence in SENTENCE_END.split(paragraph)
    ]


def normalise_word(token: str) -> str:
    """Reduce a contraction to its main word: she'll -> she, didn't -> did."""
    if token in IRREGULAR_NEGATIVES:
        return IRREGULAR_NEGATIVES[token]
    if token.endswith("n't"):
        return token[:-3]
    return CONTRACTION.sub("", token)


def tokenise(text: str) -> list[str]:
    """Return lower-case words. Numbers and punctuation are ignored."""
    text = text.replace("’", "'").lower()
    return [normalise_word(token) for token in WORD.findall(text)]


def _ranked(counts: Counter, limit: int) -> list[dict]:
    """Highest count first; ties are alphabetical so results never vary."""
    ordered = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [{"word": word, "count": count} for word, count in ordered[:limit]]


# --- The analyses, working on a list of tokenised sentences ---------------


def _word_frequency(sentences: list[list[str]]) -> list[dict]:
    counts = Counter(w for words in sentences for w in words if w not in STOP_WORDS)
    return _ranked(counts, TOP_WORDS)


def _sentence_start_words(sentences: list[list[str]]) -> list[dict]:
    # Stop words are kept: the brief excludes them only from word frequency.
    return _ranked(Counter(words[0] for words in sentences), TOP_SENTENCE_STARTS)


def _sentence_length_distribution(sentences: list[list[str]]) -> dict:
    """Sentence length in words. The standard deviation is the population
    form, because every sentence in the file is measured."""
    lengths = [len(words) for words in sentences]
    if not lengths:
        return {"sentence_count": 0, "mean": None, "median": None, "std_dev": None}
    return {
        "sentence_count": len(lengths),
        "mean": round(statistics.fmean(lengths), 2),
        "median": float(statistics.median(lengths)),
        "std_dev": round(statistics.pstdev(lengths), 2),
    }


ANALYSES = {
    "word_frequency": _word_frequency,
    "sentence_start_words": _sentence_start_words,
    "sentence_length_distribution": _sentence_length_distribution,
}


def analyse_text(text: str, selected=None) -> dict:
    """Run the selected analyses (all of them by default)."""
    names = list(ANALYSES) if selected is None else list(dict.fromkeys(selected))
    unknown = [name for name in names if name not in ANALYSES]
    if unknown or not names:
        raise ValueError(f"Choose from {', '.join(ANALYSES)}. Unknown: {unknown}")
    sentences = [w for s in split_sentences(clean_text(text)) if (w := tokenise(s))]
    return {name: ANALYSES[name](sentences) for name in names}


# --- The three functions required by the brief ----------------------------


def _analyse_file(filename: str, name: str):
    with open(filename, "rb") as file:
        return analyse_text(decode_text(file.read()), [name])[name]


def word_frequency(filename: str) -> list[dict]:
    """The 50 most frequent words, excluding the supplied stop words."""
    return _analyse_file(filename, "word_frequency")


def sentence_start_words(filename: str) -> list[dict]:
    """The 30 words that most often start a sentence."""
    return _analyse_file(filename, "sentence_start_words")


def sentence_length_distribution(filename: str) -> dict:
    """Mean, median and standard deviation of sentence length in words."""
    return _analyse_file(filename, "sentence_length_distribution")
