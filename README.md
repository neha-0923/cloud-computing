# COMM034 text analysis service

Cloud-based text analysis for the COMM034 coursework. Current stage: A1.

## Set up

Python 3.10 or later. Run these in the project folder.

macOS or Linux:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements-dev.txt

Windows PowerShell:

    py -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements-dev.txt

## Run

    python -m pytest
    python -m scripts.run_samples

The second command prints a summary and writes `results/a1_results.json`.

## Layout

| Path | Purpose |
| --- | --- |
| `analysis/` | The three A1 functions and the supplied stop-word list |
| `tests/` | Automated tests, including every sample file |
| `scripts/run_samples.py` | Runs all analyses on the sample files |
| `samples/` | Lecturer-supplied files, unmodified. `.gitattributes` stops Git changing them |
| `docs/ai-use-log.md` | Record of generative AI use, for citation |

## A1 rules

- **Cleaning:** the Project Gutenberg licence, illustration captions, italic markers and chapter headings are removed before analysis.
- **Words:** letters only, lower case. Internal hyphens and apostrophes are kept (`to-day`, `o'clock`). Contractions count as their main word (`she'll` is `she`, `didn't` is `did`).
- **Sentences:** end at `.` `!` `?` or an ellipsis followed by a capital letter or digit, or at a blank line. Titles (`Mr.`), initials and acronyms do not end a sentence.
- **Sentence starts:** stop words are included, because the brief excludes them only from word frequency.
- **Sentence length:** words per sentence, with the population standard deviation.
- **Ties:** broken alphabetically, so results are always the same.
