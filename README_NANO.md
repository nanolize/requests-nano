# requests-nano

[![nanolized by nanolize](https://img.shields.io/badge/nanolized_by-nanolize-76B900?style=flat&labelColor=050607)](https://nvlabs.github.io/nanolize/)
[![Upstream](https://img.shields.io/badge/upstream-psf%2Frequests%403c7baaa0-050607?style=flat&labelColor=16181B)](https://github.com/psf/requests/tree/3c7baaa05ab4aa49cc819ce3a819d260de19c157)
[![Rewritten Tokens](https://img.shields.io/badge/rewritten_tokens-%E2%88%9240.1%25-76B900?style=flat&labelColor=050607)](#2-size--scope-breakdown)
[![Behavior Checks](https://img.shields.io/badge/behavior_checks-101%2F101_pass-76B900?style=flat&labelColor=050607)](#3-verification--benchmarks)
[![License](https://img.shields.io/badge/license-Apache--2.0-4C7614?style=flat&labelColor=050607)](LICENSE)

A [*nanolize*](https://nvlabs.github.io/nanolize/) rewrite of [`psf/requests`](https://github.com/psf/requests/tree/3c7baaa05ab4aa49cc819ce3a819d260de19c157) at commit `3c7baaa0` — **40.1% fewer rewritten tokens** (`60,670 → 36,334`, excluding upstream's `ext/requests-logo.svg`; `−32.7%` code lines), keeping all **26 / 26 capabilities** and passing all **101 / 101 frozen behavior checks** (`2,193` test cases) and **4 / 4 installation checks**.

> The original upstream README is preserved in [`README.md`](README.md). To inspect the exact rewrite diff against the upstream snapshot, run `git diff 607d17d0 fac41122` (the upstream snapshot and the rewrite, the first two commits of this repository).

---

## 1. Nanolization Summary

| Field | Value |
|---|---|
| **Upstream Repository** | [`psf/requests`](https://github.com/psf/requests) |
| **Base Commit** | [`3c7baaa05ab4aa49cc819ce3a819d260de19c157`](https://github.com/psf/requests/tree/3c7baaa05ab4aa49cc819ce3a819d260de19c157) (`3c7baaa0`) |
| **License** | Apache License 2.0 ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)) |
| **Domain / Language** | HTTP library for humans · Python (`>=3.10`) |
| **Scope** | `all` — **26 / 26** capabilities retained (`18` verified, `5` partial, `3` internal exempt/retired; `0` dropped) |
| **Rewritten Code Size (unified, excl. SVG logo)** | `60,670 → 36,334` tokens (**−40.1%**, 59.89% retained; source `33,329`, config `3,005`) · `6,403 → 4,310` lines (**−32.7%**) · `20 → 20` files |
| **Kept Verbatim** | `7` carried files (`LICENSE`, `MANIFEST.in`, `NOTICE`, `README.md`, `pyproject.toml`, `requirements-dev.txt`, `src/requests/py.typed`) |
| **Behavior Checks** | **101 / 101 passed** (`2,193` test cases; `68` designed test files + `13` scenario files with `373` cases; `92` nanolize test files under `tests/`) |
| **Installation Checks** | **4 / 4 passed** (build, install, import) |
| **Performance Criteria** | Not measured (`performance=off`) |
| **Run Status** | `completed_with_gaps` (see [Section 4](#4-verification-scope--known-gaps)) |
| **Run Cost & Wall Time** | `$121.69` · `1h 16min` |
| **Harness & Agent** | *nanolize* (`main@e79de5dd`, v0.8.0) · Claude Fable 5.2 (`effort=high`, `scope=all`, `unattended=on`, `pair=on`, `parallel=on`, `untested=rewrite`) · `2026-12-02` |

---

## 2. Size & Scope Breakdown

Measured across source and configuration files (excluding tests; tiktoken `cl100k_base`):

| Category | Files (Orig → Nano) | Lines (Orig → Nano) | Tokens (Orig → Nano) | Token Change |
|---|---:|---:|---:|---:|
| **Rewritten source & config (unified)** (nano: `33,329` source, `3,005` config) | 20 → 20 (code) | 6,403 → 4,310 | 60,670 → 36,334 | **−40.1%** |
| **Kept verbatim** (`LICENSE`, `MANIFEST.in`, `NOTICE`, `README.md`, `pyproject.toml`, `requirements-dev.txt`, `py.typed`) | 7 → 7 | — | — | 0.0% |

- Note on raw job-reported ratio: Upstream includes `ext/requests-logo.svg` (`559,761` tokens), which inflated the raw job-reported baseline to `620,431` tokens (`5.86%`). The unified metric (`60,670 → 36,334`, **−40.1%**) excludes that SVG asset and carried metadata files.

---

## 3. Verification & Benchmarks

### 3.1 Run Verification Summary

| Verification Track | Result | Notes |
|---|---|---|
| **Frozen behavior checks** | **101 / 101 pass** | `2,193` test cases (`68` designed test files + `13` scenario files with `373` cases under `tests/nanolize_contracts/`, plus migrated/retained upstream tests) |
| **Installation checks** | **4 / 4 pass** | Package builds, installs, and imports `requests` cleanly |
| **Performance criteria** | Not measured | `performance=off` for the 2026-12-02 benchmark batch |
| **Run cost & wall time** | `$121.69` · `1h 16min` | End-to-end *nanolize* rewrite run (queueing not counted) |

---

## 4. Verification Scope & Known Gaps

*nanolize* reports verification outcomes and boundaries explicitly rather than claiming complete equivalence:

- **Recorded run gaps (`completed_with_gaps`)**:
  - `behavior_obligations_incomplete`: `2` capabilities (`package-init`, `status-codes`) had no knockout-effective test and were rewritten under `untested=rewrite`; together with their `3` parent groups (`messages`, `requests-library`, `support`), `5` capabilities are marked partial.
  - `original_checks_not_verified`: Of `304` original tests across `8` checks, `62` were kept verbatim, `232` migrated, `5` excluded with reason, and `5` in `api` left acceptance at conversion due to internal `urllib3.poolmanager` coupling (`0` use only the public interface).
- **Internal capabilities without direct check**: `3` internal capabilities (`docs-build`, `packaging`, `project-tooling`) were rewritten and marked exempt/retired (`18` verified + `5` partial + `3` exempt = `26`).
- **Upstream baseline skips**: `14`–`15` upstream test cases were skipped by upstream itself on both trees.
- **No performance checks**: Run executed with `performance=off`.
- **Advisory size target**: `59.89%` retained on unified source & config (`−40.1%`) vs 50% advisory target.

---

## 5. Quick Start

### Installation

Requires Python 3.10+.

```bash
git clone https://github.com/nanolize/requests-nano.git
cd requests-nano

python -m pip install -e .
```

### Basic Usage

```python
import requests

r = requests.get("https://httpbin.org/get", params={"source": "requests-nano"})
print(r.status_code, r.json()["args"])
```

### Running Tests

```bash
# Run frozen nanolize contract tests
python -m pytest tests/nanolize_contracts

# Run full test suite
python -m pytest tests
```

---

## 6. Repository Layout & Differences from Upstream

### Layout

- `src/requests/` — Rewritten HTTP library (`adapters.py`, `api.py`, `auth.py`, `certs.py`, `compat.py`, `cookies.py`, `exceptions.py`, `help.py`, `hooks.py`, `models.py`, `packages.py`, `sessions.py`, `status_codes.py`, `structures.py`, `utils.py`, `__init__.py`, `__version__.py`)
- `docs/` & `ext/` — Docs configuration and extension metadata
- `tests/` — Upstream tests plus `92` frozen contract, scenario, and recovered test files under `tests/`
- `pyproject.toml`, `setup.py`, `MANIFEST.in` — Packaging configuration

### Key Differences from Upstream (`3c7baaa0`)

- **Rewritten full package**: All `20` Python source files rewritten cleanly (`6,403 → 4,310` lines, `−32.7%`; `60,670 → 36,334` unified tokens, `−40.1%`) while maintaining public API compatibility.
- **Non-functional repo files trimmed**: `.github/`, `.coveragerc`, `.pre-commit-config.yaml`, `.readthedocs.yaml`, `AUTHORS.rst`, `HISTORY.md`, `Makefile`, `tox.ini`, and `ext/requests-logo.svg` were removed during nanolization.
- **Preserved documentation**: Upstream [`README.md`](README.md) is kept at the repository root with a top notice linking here, and [`LICENSE`](LICENSE) / [`NOTICE`](NOTICE) are preserved verbatim.
- **Inspecting exact changes**: Commit 1 (`607d17d0`) is the unmodified upstream snapshot at `3c7baaa0`; Commit 2 (`fac41122`) applies the nanolized rewrite and documentation. Later commits change this document only.

---

## 7. About *nanolize*, License & Citation

[*nanolize*](https://nvlabs.github.io/nanolize/) rewrites a repository from scratch into a nano one — cutting code tokens while preserving selected behaviors under frozen verification.

- **Project Page**: [nvlabs.github.io/nanolize/](https://nvlabs.github.io/nanolize/)
- **Documentation**: [ggeeyyi.github.io/nanolize-docs/](https://ggeeyyi.github.io/nanolize-docs/)
- **Organization**: [github.com/nanolize](https://github.com/nanolize)

### License & Attribution

This repository is a derivative work of [Requests](https://github.com/psf/requests) and remains licensed under the **Apache License 2.0** (see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE)). All original copyrights belong to Kenneth Reitz and the Python Software Foundation / Requests contributors.

### Citation

```bibtex
@misc{psf_requests,
  title        = {Requests: HTTP for Humans},
  author       = {Kenneth Reitz and Requests contributors},
  howpublished = {\url{https://github.com/psf/requests}},
  year         = {2011}
}

@techreport{nanolize2026,
  title  = {nanolize Code with Agents},
  author = {{nanolize Contributors}},
  year   = {2026}
}
```
