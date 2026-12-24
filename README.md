# COMM034 text analysis service

Cloud-based text analysis for the COMM034 coursework. Current stage: A2 (code written, not yet deployed).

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
| `service/processing.py` | A2 steps shared by both functions: read, analyse, save, log |
| `main.py` | A2 Cloud Run functions: `analyse_http` and `analyse_upload` |
| `tests/` | Automated tests, including every sample file. Cloud Storage is faked |
| `scripts/run_samples.py` | Runs all analyses on the sample files |
| `samples/` | Lecturer-supplied files, unmodified. `.gitattributes` stops Git changing them |
| `docs/setup-steps.md` | Google Cloud setup, step by step |
| `docs/ai-use-log.md` | Record of generative AI use, for citation |

## A1 rules

- **Cleaning:** the Project Gutenberg licence, illustration captions, italic markers and chapter headings are removed before analysis.
- **Words:** letters only, lower case. Internal hyphens and apostrophes are kept (`to-day`, `o'clock`). Contractions count as their main word (`she'll` is `she`, `didn't` is `did`).
- **Sentences:** end at `.` `!` `?` or an ellipsis followed by a capital letter or digit, or at a blank line. Titles (`Mr.`), initials and acronyms do not end a sentence.
- **Sentence starts:** stop words are included, because the brief excludes them only from word frequency.
- **Sentence length:** words per sentence, with the population standard deviation.
- **Ties:** broken alphabetically, so results are always the same.

## A2: choosing the analyses

The names are `word_frequency`, `sentence_start_words` and `sentence_length_distribution`.
Use any one or any combination. Leave the choice out to run all three.

- **Over the web:** send `{"object": "book.txt", "analyses": ["word_frequency"]}` to `analyse_http`.
- **On upload:** give the file the custom metadata `analyses=word_frequency+sentence_start_words`.

Results are saved in the results bucket as `<file>/<version>/<analyses>.json`.
Files must be `.txt` and no larger than 5 MB.

| Error | Status |
| --- | --- |
| Bad request or unknown analysis | 400 |
| File not found | 404 |
| File too large | 413 |
| Not a text file | 415 |
