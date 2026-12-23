# Python Pro Hub — Verified Code Lab

Companion repository for **[pythonprohub.com](https://pythonprohub.com/)**, containing runnable helpers, reproducible benchmarks, and automated `pytest` verification across **Python 3.12, 3.13, and 3.14** on **Linux and Windows**.

## Pillars & Guides

| Directory | Site Pillar |
| :--- | :--- |
| [`errors/`](errors/) | [Production Debugging & Python Errors](https://pythonprohub.com/ultimate-python-debugging-guide/) |
| `benchmarks/` *(upcoming)* | [Data Science, Polars & DuckDB](https://pythonprohub.com/python-data-science-roadmap/) |
| `information-science/` *(upcoming)* | Information Retrieval, Hybrid Search & Evaluation |
| `ai-engineering/` *(upcoming)* | Applied AI, RAG & Local LLM Engineering |
| `tools/` *(upcoming)* | Free Browser Developer Tools |

## Current Modules

- [`errors/oserror_errno_22.py`](errors/oserror_errno_22.py) — Path sanitization, Unicode bidi stripping, `file://` URI parsing, and safe epoch conversion for [How to Fix OSError: [Errno 22] Invalid argument in Python](https://pythonprohub.com/python-errors/oserror-errno-22-invalid-argument-file-paths/).

## Run Tests Locally

```bash
python -m pip install -e ".[dev]"
pytest
```

Without `pytest`, you can also execute the test functions via Python:

```bash
python -m unittest discover -s tests -v
```
