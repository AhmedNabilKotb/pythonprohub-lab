# Python Pro Hub — Verified Code Lab

Companion repository for **[pythonprohub.com](https://pythonprohub.com/)**, containing runnable helpers, reproducible benchmarks, and automated `pytest` verification across **Python 3.12, 3.13, and 3.14** on **Ubuntu Linux, Windows, and macOS**.

## Pillars & Guides

| Directory | Site Pillar |
| :--- | :--- |
| [`errors/`](errors/) | [Production Debugging & Python Errors](https://pythonprohub.com/ultimate-python-debugging-guide/) |
| `benchmarks/` *(upcoming)* | [Data Science, Polars & DuckDB](https://pythonprohub.com/python-data-science-roadmap/) |
| `information-science/` *(upcoming)* | Information Retrieval, Hybrid Search & Evaluation |
| `ai-engineering/` *(upcoming)* | Applied AI, RAG & Local LLM Engineering |
| `tools/` *(upcoming)* | Free Browser Developer Tools |

## Current Modules

- [`errors/oserror_errno_22.py`](errors/oserror_errno_22.py) — [How to Fix OSError: [Errno 22] Invalid argument in Python](https://pythonprohub.com/python-errors/oserror-errno-22-invalid-argument-file-paths/)
- [`errors/permissionerror_errno_13.py`](errors/permissionerror_errno_13.py) — [How to Fix PermissionError: [Errno 13] Permission denied in Python](https://pythonprohub.com/python-errors/permissionerror-errno-13-permission-denied/)
- [`errors/syntaxerror_invalid_character.py`](errors/syntaxerror_invalid_character.py) — [How to Fix SyntaxError: invalid character in identifier in Python](https://pythonprohub.com/python-errors/syntaxerror-invalid-character-in-identifier/)
- [`errors/importerror_cannot_import_name.py`](errors/importerror_cannot_import_name.py) — [How to Fix ImportError: cannot import name 'X' from 'Y' in Python](https://pythonprohub.com/python-errors/importerror-cannot-import-name/)
- [`errors/typeerror_nonetype_not_callable.py`](errors/typeerror_nonetype_not_callable.py) — [How to Fix TypeError: 'NoneType' object is not callable in Python](https://pythonprohub.com/python-errors/typeerror-nonetype-object-is-not-callable/)

## Run Tests Locally

```bash
python -m pip install -e ".[dev]"
pytest -v
```

Without `pytest`, run via `unittest`:

```bash
python -m unittest discover -s tests -v
```
