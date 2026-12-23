from pathlib import Path

import pytest

from analysis import (
    analyse_text, decode_text, sentence_length_distribution,
    sentence_start_words, word_frequency,
)
from analysis.stopwords import STOP_WORDS
from analysis.text_analysis import clean_text, split_sentences, tokenise

SAMPLES = sorted((Path(__file__).parent.parent / "samples").glob("*.txt"))


def test_small_file_with_answers_worked_out_by_hand(tmp_path):
    file = tmp_path / "small.txt"
    file.write_text("The cat sat. The cat ran away! Did a dog run?", encoding="utf-8")
    assert word_frequency(str(file))[0] == {"word": "cat", "count": 2}
    assert sentence_start_words(str(file)) == [
        {"word": "the", "count": 2}, {"word": "did", "count": 1}]
    # Lengths 3, 4, 4
    assert sentence_length_distribution(str(file)) == {
        "sentence_count": 3, "mean": 3.67, "median": 4.0, "std_dev": 0.47}


@pytest.mark.parametrize("text, expected", [
    ("Mr. Darcy left. He was cross.", 2),
    ("Watson, M.D., spoke. J. H. Watson sat.", 2),
    ("It was I. He knew.", 2),
    ("“Is it you?” said Emma. “Yes!”", 2),
    ("“Stop!” He ran.", 2),
    ("No full stop here\n\nNew paragraph", 2),
    ("One line\nwrapped onto two.", 1),
    ("It cost 3.50 today.", 1),
])
def test_sentence_boundaries(text, expected):
    assert len(split_sentences(text)) == expected


@pytest.mark.parametrize("text, expected", [
    ("She’ll go", ["she", "go"]),
    ("I didn't, won't, can't", ["i", "did", "will", "can"]),
    ("Emma's to-day o'clock", ["emma", "to-day", "o'clock"]),
    ("wait--what—now 42", ["wait", "what", "now"]),
    ("CAFÉ café", ["café", "café"]),
])
def test_words(text, expected):
    assert tokenise(text) == expected


def test_non_prose_is_removed():
    text = ("CHAPTER I.\r\n\r\n[Illustration: A [small] cat]\r\n\r\n_Real_ prose.\r\n\r\n"
            "*** END OF THE PROJECT GUTENBERG EBOOK X ***\r\nLicence.")
    assert clean_text(text).strip() == "Real prose."


@pytest.mark.parametrize("text", ["", "   \n\n", "... !!! 123"])
def test_no_words(text):
    result = analyse_text(text)
    assert result["word_frequency"] == [] and result["sentence_start_words"] == []
    assert result["sentence_length_distribution"]["sentence_count"] == 0


def test_any_combination_can_be_selected():
    assert list(analyse_text("Hi.", ["word_frequency"])) == ["word_frequency"]
    for bad in ([], ["nonsense"]):
        with pytest.raises(ValueError):
            analyse_text("Hi.", bad)


def test_decoding():
    assert decode_text(b"\xef\xbb\xbfHi") == "Hi"
    assert decode_text("café".encode("cp1252")) == "café"
    with pytest.raises(ValueError):
        decode_text(b"PK\x00\x01")


def test_stop_word_list_is_the_supplied_one():
    assert len(STOP_WORDS) == 127


@pytest.mark.parametrize("path", SAMPLES, ids=lambda p: p.stem)
def test_every_sample(path):
    result = analyse_text(decode_text(path.read_bytes()))
    words = [r["word"] for r in result["word_frequency"]]
    assert len(words) == 50 and not STOP_WORDS & set(words)
    assert "gutenberg" not in words
    assert len(result["sentence_start_words"]) == 30
    assert result["sentence_length_distribution"]["sentence_count"] > 1000
