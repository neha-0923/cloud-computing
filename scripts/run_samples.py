"""Run all three analyses on every sample. From the project folder:

    python -m scripts.run_samples
"""

import json
import time
from pathlib import Path

from analysis import analyse_text, decode_text

ROOT = Path(__file__).parent.parent


def main():
    results = {}
    print(f"{'File':<38}{'Sentences':>10}{'Mean':>8}{'Median':>8}{'Std dev':>9}{'Seconds':>9}  Top words")
    for path in sorted((ROOT / "samples").glob("*.txt")):
        started = time.perf_counter()
        result = analyse_text(decode_text(path.read_bytes()))
        seconds = time.perf_counter() - started
        results[path.name] = result
        s = result["sentence_length_distribution"]
        top = ", ".join(r["word"] for r in result["word_frequency"][:5])
        print(f"{path.name:<38}{s['sentence_count']:>10}{s['mean']:>8}{s['median']:>8}"
              f"{s['std_dev']:>9}{seconds:>9.2f}  {top}")
    output = ROOT / "results" / "a1_results.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nFull results: {output}")


if __name__ == "__main__":
    main()
