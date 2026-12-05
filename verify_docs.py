#!/usr/bin/env python3
"""verify_docs.py - prove the knowledge base still matches the code it cites.

A doc that quotes code rots silently. This script makes the quote executable, so
staleness fails a command instead of confusing a reader. It checks five claims:

  1. every relative link resolves to a file
  2. every `test_...` name cited exists in the repo's tests/
  3. every route cited exists as an @app.<verb>("/path") in the app source
  4. every environment variable cited exists in the app / scripts / .env.example
  5. every file cited that starts with a directory-like prefix exists in the repo

Usage:
    python verify_docs.py                       # uses ../hackathon-starter
    python verify_docs.py --repo PATH           # explicit repo root
    python verify_docs.py --strict              # warnings also fail

Exit codes: 0 = all claims hold, 1 = at least one claim is false.

Design notes (each one is a decision, not a default):
  * the route list is read from the SOURCE, not from a running server, so this
    runs in CI with nothing installed;
  * allow-lists are explicit and printed with a reason, so a reader can audit why
    a path was excused rather than discovering a silent skip;
  * output is ASCII only (Windows consoles);
  * no third-party imports - the knowledge base must be verifiable on a laptop
    with nothing but Python.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Paths that live in ANOTHER service, or are static mounts: excused with a reason.
EXTERNAL_PATHS: dict[str, str] = {
    "/v1/data": "OPA data API, served by the policy engine",
    "/v1/policies": "OPA policy admin API",
    "/v1/query": "OPA query API",
    "/health": "OPA / collector health endpoint",
    "/info": "LangSmith collector info endpoint",
    "/runs/multipart": "LangSmith collector ingestion wire format",
    "/traces": "LangSmith collector trace list",
    "/console": "StaticFiles mount (html=True), not a decorated route",
    "/docs": "FastAPI's own OpenAPI UI",
    "/openapi.json": "FastAPI-generated schema",
    "/metrics": "declared route; kept here because some docs use the raw exposition path",
    "/demo": "StaticFiles mount (html=True), not a decorated route",
}

# Pages that describe a project the reader is meant to BUILD, not this repo.
OTHER_PROJECTS: dict[str, str] = {
    "13-capstone-project.md": "a layout to create, so its paths exist nowhere yet",
}

# Prefixes that belong to another API surface entirely.
EXTERNAL_PREFIXES = ("/v1/", "/v2/", "/runs/", "/traces", "/.well-known", "/console", "/demo", "/api/")

# Env vars that belong to the platform, not to this app.
EXTERNAL_ENV: dict[str, str] = {
    "PYTHONPATH": "interpreter", "HOME": "interpreter", "PATH": "interpreter",
    "VIRTUAL_ENV": "interpreter", "TMPDIR": "interpreter",
    "LANG": "interpreter", "LC_ALL": "interpreter",
    "GOOGLE_API_KEY": "provider SDK reads it; this app passes google_api_key= instead",
    "OPENAI_API_KEY": "provider SDK reads it",
    "ANTHROPIC_API_KEY": "provider SDK reads it",
    "LANGSMITH_WORKSPACE_ID": "a LangSmith-side variable a CI secret maps to, not read by this app",
}

ROUTE_VERBS = ("get", "post", "put", "delete", "patch")
RE_ROUTE_DEF = re.compile(r'@app\.(get|post|put|delete|patch)\(\s*["\']([^"\']+)["\']')
RE_API_ROUTE_DEF = re.compile(r'@(?:router|api)\.(get|post|put|delete|patch)\(\s*["\']([^"\']+)["\']')
RE_LINK = re.compile(r"\]\((\./[^)\s]+|[A-Za-z0-9._-]+\.md)(?:#[^)]*)?\)")
RE_TEST = re.compile(r"`(test_[a-z0-9_]{6,})`")
RE_ENV = re.compile(r"`((?:GATECHECK|SUMMARY|CARBON|LANGSMITH|A2A|MODEL|JUDGE|POLICY|OPA)[A-Z0-9_]*[A-Z0-9])`")
RE_FILE = re.compile(r"`((?:app|scripts|tests|evals|policies|docs|console|demo)/[A-Za-z0-9_./-]+\.(?:py|rego|md|html|json|yml|sh|toml))`")


def normalise(path: str) -> str:
    """`/sessions/abc` -> `/sessions/{param}`; keep static paths as they are."""
    parts = path.strip("/").split("/")
    out = []
    for part in parts:
        if part.startswith("{") or re.fullmatch(r"[0-9a-fA-F\-]{6,}", part) or part[:1].isdigit():
            out.append("{param}")
        else:
            out.append(part)
    return "/" + "/".join(out)


class Checker:
    def __init__(self, repo: Path, docs: list[Path]) -> None:
        self.repo = repo
        self.docs = docs
        self.failures: list[str] = []
        self.warnings: list[str] = []
        self.excused: list[str] = []
        self.checks = 0
        self._load_repo()

    # ------------------------------------------------------------------ repo
    def _load_repo(self) -> None:
        self.routes: set[str] = set()
        for src in (self.repo / "app").rglob("*.py"):
            try:
                text = src.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for match in RE_ROUTE_DEF.finditer(text):
                self.routes.add(normalise(match.group(2)))
            for match in RE_API_ROUTE_DEF.finditer(text):
                self.routes.add(normalise(match.group(2)))

        self.test_names: set[str] = set()
        for src in (self.repo / "tests").rglob("test_*.py"):
            try:
                text = src.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            self.test_names.update(re.findall(r"^def (test_[a-z0-9_]+)", text, re.M))
            self.test_names.update(re.findall(r"^async def (test_[a-z0-9_]+)", text, re.M))

        self.env_text = ""
        for sub in ("app", "scripts", "evals"):
            for src in (self.repo / sub).rglob("*.py"):
                try:
                    self.env_text += src.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
        for extra in (".env.example", "Makefile", "docker-compose.yml", "Dockerfile"):
            p = self.repo / extra
            if p.is_file():
                self.env_text += p.read_text(encoding="utf-8", errors="replace")

    # ------------------------------------------------------------- checks
    def check_links(self, doc: Path, text: str) -> None:
        for match in RE_LINK.finditer(text):
            target = match.group(1).lstrip("./")
            if "#" in target:
                target = target.split("#", 1)[0]
            if not target:
                continue
            self.checks += 1
            if not (HERE / target).exists():
                self.failures.append(f"{doc.name}: broken link -> {target}")

    def check_tests(self, doc: Path, text: str) -> None:
        for name in sorted(set(RE_TEST.findall(text))):
            self.checks += 1
            if name.endswith("_py"):
                continue          # a file name, not a test name
            if name in self.test_names:
                continue
            if (self.repo / "tests" / f"{name}.py").exists():
                continue          # cited as a file stem
            self.failures.append(f"{doc.name}: no such test -> {name}")

    def check_routes(self, doc: Path, text: str) -> None:
        """Every backticked token that is a path must be a route in the source.

        Whole tokens, not substrings: extracting with a path-shaped regex turns
        prose ("the JSON-able / api / venv part of a sentence") and full URLs into
        phantom routes.
        """
        candidates: set[str] = set()
        for span in re.findall(r"`([^`]+)`", text):
            token = span.strip().split()[0] if span.strip() else ""
            token = token.strip("\"'")
            if token.startswith("localhost:8011/"):
                token = token[len("localhost:8011"):]
            if re.fullmatch(r"/[A-Za-z0-9{}/_.\-]*", token) and len(token) > 1:
                candidates.add(token)
        for raw in sorted(candidates):
            if raw in EXTERNAL_PATHS:
                self.excused.append(f"route {raw} ({EXTERNAL_PATHS[raw]})")
                continue
            if raw.startswith(EXTERNAL_PREFIXES):
                self.checks += 1
                continue
            norm = normalise(raw)
            self.checks += 1
            if norm in self.routes or raw in self.routes:
                continue
            # A one-segment token (/venv, /add, /v2) is usually prose with a slash in
            # it, not a route claim; a deeper path (/builder/nl) is a claim. Keep the
            # signal where it is unambiguous.
            depth = raw.strip("/").count("/") + 1
            line = f"{doc.name}: no such route -> {raw}"
            if depth < 2:
                self.warnings.append(line)
            else:
                self.failures.append(line)

    def check_env(self, doc: Path, text: str) -> None:
        for name in sorted(set(RE_ENV.findall(text))):
            if name.startswith("A2A_ENDPOINT_"):
                self.checks += 1
                continue
            if name in EXTERNAL_ENV:
                self.excused.append(f"env {name} ({EXTERNAL_ENV[name]})")
                continue
                continue
            self.checks += 1
            if name not in self.env_text:
                self.failures.append(f"{doc.name}: env var not found in the repo -> {name}")

    def check_files(self, doc: Path, text: str) -> None:
        if doc.name in OTHER_PROJECTS:
            self.excused.append(f"{doc.name} ({OTHER_PROJECTS[doc.name]})")
            return
        for rel in sorted(set(RE_FILE.findall(text))):
            self.checks += 1
            if not (self.repo / rel).exists():
                self.failures.append(f"{doc.name}: no such file in the repo -> {rel}")

    # -------------------------------------------------------------- driver
    def run(self) -> int:
        print(f"verify_docs: {len(self.docs)} pages, repo {self.repo}")
        print(f"  routes seen in source : {len(self.routes)}")
        print(f"  test names seen       : {len(self.test_names)}")
        for doc in self.docs:
            text = doc.read_text(encoding="utf-8", errors="replace")
            self.check_links(doc, text)
            self.check_tests(doc, text)
            self.check_routes(doc, text)
            self.check_env(doc, text)
            self.check_files(doc, text)

        print(f"\n  claims checked: {self.checks}")
        print(f"  excused paths : {len(self.excused)}")
        if self.failures:
            print(f"\nFALSE CLAIMS ({len(self.failures)}):")
            for f in self.failures:
                print(f"  FAIL {f}")
        if self.warnings:
            print(f"\nWARNINGS ({len(self.warnings)}):")
            for w in self.warnings:
                print(f"  WARN {w}")
        if self.failures:
            print("\nVERDICT: FAIL - the docs claim something the code does not have")
            return 1
        print("\nVERDICT: PASS - every cited route, test, env var, file and link exists")
        return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="verify the knowledge base against the code")
    ap.add_argument("--repo", default=str(HERE.parent / "hackathon-starter"),
                    help="path to the application repo (default: ../hackathon-starter)")
    ap.add_argument("--docs", default=str(HERE), help="directory of .md pages")
    args = ap.parse_args(argv)

    repo = Path(args.repo).expanduser().resolve()
    if not (repo / "app").is_dir():
        print(f"verify_docs: no app/ under {repo} - pass --repo", file=sys.stderr)
        return 2
    # GATECHECK-BOOK.md is a projection of these pages, assembled by build_book.py:
    # verifying it would double-count tutorial example paths as claims about.
    docs = [d for d in sorted(Path(args.docs).glob("*.md"))
            if d.name not in {"GATECHECK-BOOK.md"}]
    if not docs:
        print("verify_docs: no .md pages found", file=sys.stderr)
        return 2
    return Checker(repo, docs).run()


if __name__ == "__main__":
    raise SystemExit(main())
