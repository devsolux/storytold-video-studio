PYTHON_VERSION ?= 3.11
VENV_DIR ?= .venv
BASE_PYTHON ?= $(shell command -v python$(PYTHON_VERSION) 2>/dev/null || command -v python3 2>/dev/null || command -v python 2>/dev/null)
# RUN_PYTHON is quoted at every use below: the checkout path may contain
# spaces, and unquoted it word-splits in sh, which makes ensure-venv
# misreport a perfectly good interpreter as a missing one.
RUN_PYTHON = $(shell for dir in "$$VIRTUAL_ENV" "$$CONDA_PREFIX" "$(VENV_DIR)"; do if [ -n "$$dir" ] && [ -x "$$dir/bin/python" ]; then printf "%s/bin/python" "$$dir"; exit 0; elif [ -n "$$dir" ] && [ -x "$$dir/Scripts/python.exe" ]; then printf "%s/Scripts/python.exe" "$$dir"; exit 0; fi; done; if [ "$(OS)" = "Windows_NT" ]; then printf "%s/Scripts/python.exe" "$(VENV_DIR)"; else printf "%s/bin/python" "$(VENV_DIR)"; fi)
PIP = "$(RUN_PYTHON)" -m pip

.DEFAULT_GOAL := setup

.PHONY: setup install install-dev install-gpu bootstrap test test-contracts lint lint-fix format format-check clean clean-all \
	check-base-python preflight venv ensure-venv build verify-package dist release release-bundle release-catalog \
	ci ci-matrix ci-extras check-python-floor security audit hooks

# ---- Virtual environment ----

ensure-venv:
	@if [ -n "$$VIRTUAL_ENV" ] && { [ -x "$$VIRTUAL_ENV/bin/python" ] || [ -x "$$VIRTUAL_ENV/Scripts/python.exe" ]; }; then \
		echo "==> Using active virtual environment: $$VIRTUAL_ENV"; \
	elif [ -n "$$CONDA_PREFIX" ] && { [ -x "$$CONDA_PREFIX/bin/python" ] || [ -x "$$CONDA_PREFIX/Scripts/python.exe" ]; }; then \
		echo "==> Using active conda environment: $$CONDA_PREFIX"; \
	elif [ -x "$(VENV_DIR)/bin/python" ] || [ -x "$(VENV_DIR)/Scripts/python.exe" ]; then \
		echo "==> Using existing virtual environment: $(VENV_DIR)"; \
	elif command -v uv >/dev/null 2>&1; then \
		echo "==> Creating virtual environment with uv (Python $(PYTHON_VERSION)+): $(VENV_DIR)"; \
		uv venv --python $(PYTHON_VERSION) "$(VENV_DIR)"; \
	else \
		if [ -z "$(BASE_PYTHON)" ]; then \
			echo "ERROR: Python $(PYTHON_VERSION)+ is required, but no python executable was found."; \
			exit 1; \
		fi; \
		"$(BASE_PYTHON)" -c "import sys; required=tuple(map(int, '$(PYTHON_VERSION)'.split('.')[:2])); raise SystemExit(0 if sys.version_info[:2] >= required else 1)" || { \
			echo "ERROR: storytold-video requires Python $(PYTHON_VERSION)+."; \
			echo "Install uv or Python $(PYTHON_VERSION)+, then run make again."; \
			exit 1; \
		}; \
		echo "==> Creating virtual environment with Python venv: $(VENV_DIR)"; \
		"$(BASE_PYTHON)" -m venv "$(VENV_DIR)" || { \
			echo "ERROR: Could not create $(VENV_DIR). Install uv or ensure python venv support is available."; \
			exit 1; \
		}; \
	fi
	@"$(RUN_PYTHON)" -c "import sys; required=tuple(map(int, '$(PYTHON_VERSION)'.split('.')[:2])); raise SystemExit(0 if sys.version_info[:2] >= required else 1)" || { \
		echo "ERROR: storytold-video requires Python $(PYTHON_VERSION)+."; \
		echo "Current interpreter is $$("$(RUN_PYTHON)" -c 'import sys; print(\".\".join(map(str, sys.version_info[:3])))' 2>/dev/null || echo unavailable): $(RUN_PYTHON)"; \
		echo "Activate a compatible environment or remove it so make can create $(VENV_DIR)."; \
		exit 1; \
	}
	@"$(RUN_PYTHON)" -m pip --version >/dev/null 2>&1 || "$(RUN_PYTHON)" -m ensurepip --upgrade >/dev/null

venv: ensure-venv
	@echo "==> Virtual environment ready."
	@echo "    Python: $(RUN_PYTHON)"
	@if [ -z "$$VIRTUAL_ENV" ] && [ -z "$$CONDA_PREFIX" ]; then if [ "$(OS)" = "Windows_NT" ]; then echo "    Activate with: $(VENV_DIR)\\Scripts\\Activate.ps1"; else echo "    Activate with: source $(VENV_DIR)/bin/activate"; fi; fi

# ---- One-command setup ----

# pip bundles its own certifi; upgrading the application dependency is not enough.
# pip 26.2.2 is the first release vendoring certifi 2026.10.19 (the trust floor);
# 26.3.1 vendors 2026.10.23. No upper bound: pip is calendar-versioned.
# Keep this out of ensure-venv so test commands do not install packages.
bootstrap: ensure-venv
	$(PIP) install 'pip>=26.3.1'

setup: bootstrap
	@echo "==> Installing storytold-video (editable) and its dependencies..."
	$(PIP) install -e .
	@echo ""
	@echo "==> Installing free offline TTS (Piper)..."
	$(PIP) install -e ".[tts]" || echo "  [skip] piper-tts install failed — TTS will need a host-connected MCP server instead"
	@echo ""
	"$(RUN_PYTHON)" -c "import shutil, os; e=os.path.exists('.env'); shutil.copy('.env.example','.env') if not e else None; print('==> Created .env from .env.example — add optional keys there.' if not e else '==> .env already exists — skipping.')"
	@echo ""
	@echo "Done! Open this project in your AI coding assistant and start creating."
	@echo "  No API key is needed: remote generation uses the MCP servers your AI host has connected."
	@echo "  Optional: add free stock-media keys (Pexels, Pixabay, Freesound) to .env."
	@echo "  Optional: run 'make install-gpu' if you have an NVIDIA GPU."
	@echo "  Composition and final export run in the native FilmCraft app through your AI host's MCP connection."

# ---- Individual installs ----

install: bootstrap
	$(PIP) install -e .

install-dev: bootstrap
	$(PIP) install -e ".[dev]"

install-gpu: bootstrap
	$(PIP) install -e ".[gpu]"

# ---- Testing ----

test: ensure-venv
	"$(RUN_PYTHON)" -m pytest tests/ -v

test-contracts: ensure-venv
	"$(RUN_PYTHON)" -m pytest tests/contracts/ -v

# ---- Utilities ----

preflight: ensure-venv
	"$(RUN_PYTHON)" -c "from storytold_video.tools.tool_registry import registry; import json; registry.discover(); print(json.dumps(registry.provider_menu(), indent=2))"

# Ruff (dev extra) lints and formats the Python sources; settings in
# pyproject.toml [tool.ruff]. lint-fix applies ruff's safe fixes only.
lint: ensure-venv
	"$(RUN_PYTHON)" -m compileall -q src/storytold_video backlot scripts tests
	"$(RUN_PYTHON)" -m ruff check .

lint-fix: ensure-venv
	"$(RUN_PYTHON)" -m ruff check --fix .

format: ensure-venv
	"$(RUN_PYTHON)" -m ruff format .

format-check: ensure-venv
	"$(RUN_PYTHON)" -m ruff format --check .

# ---- Packaging ----

# Wheel and sdist into dist/ (needs the [dev] extra for `build`).
build: ensure-venv
	"$(RUN_PYTHON)" -m build --outdir dist .

# Build the wheel, install it into a fresh virtualenv outside the checkout and
# check registry discovery, manifests, schemas, the native catalog and Backlot.
# Offline with a warm uv cache: make verify-package VERIFY_ARGS="--no-isolation --offline"
verify-package: ensure-venv
	"$(RUN_PYTHON)" scripts/verify_wheel_install.py $(VERIFY_ARGS)

# ---- Host plugin ----
# The Agent Plugins package for Claude Code, Codex CLI and the other hosts in
# docs/PLUGIN_DISTRIBUTION.md, built from plugin/plugin.toml by scripts/plugin_package.py.
# It is separate from the Python wheel (make build), which its skills need installed.

# dist/storytold-video-<version>-plugin.zip, verified from a fresh extraction, plus a
# local marketplace in dist/marketplace/ (Claude Code and Codex catalogs).
dist: ensure-venv
	"$(RUN_PYTHON)" scripts/plugin_package.py dist

# .claude-plugin/marketplace.json: the Claude Code catalog that installs this version's
# plugin ZIP from its GitHub release, pinned by SHA-256. Commit it with the version bump.
release-catalog: dist
	"$(RUN_PYTHON)" scripts/plugin_package.py catalog

# dist/release/<version>/: the plugin ZIP, the marketplace ZIP, SHA256SUMS and release.json,
# from a clean git revision after lint, format-check and the tests, once the committed
# catalog installs exactly that ZIP. TAG=v<version> also checks the tag.
TAG ?=
release-bundle: ensure-venv
	"$(RUN_PYTHON)" scripts/plugin_package.py release-check $(if $(TAG),--tag "$(TAG)")
	@$(MAKE) --no-print-directory lint
	@$(MAKE) --no-print-directory format-check
	@$(MAKE) --no-print-directory test
	@$(MAKE) --no-print-directory dist
	"$(RUN_PYTHON)" scripts/plugin_package.py release $(if $(TAG),--tag "$(TAG)")

# The GitHub release: make release-bundle, then tag v<version> at HEAD (which must
# already be on origin/main), push the tag and create the release with the bundle's
# files and the version's CHANGELOG.md section as notes (needs gh, signed in).
release: release-bundle
	"$(RUN_PYTHON)" scripts/plugin_package.py publish $(if $(TAG),--tag "$(TAG)")

# ---- Local CI and security checks ----
# These run on this machine; GitHub Actions is not used for CI. Install the git
# hooks with `make hooks` (pre-commit: ruff fixes + format + lint + gitleaks; pre-push: test,
# security, audit). Tools: gitleaks, trivy and pre-commit (brew install
# gitleaks trivy pre-commit); actionlint and zizmor only if a release workflow
# is added under .github/workflows.

# Venvs and logs for ci-matrix, ci-extras and check-python-floor (delete freely).
CI_DIR ?= .ci
# requires-python floor through the latest stable CPython minor.
CI_PYTHONS ?= 3.11 3.12 3.13 3.14 3.15
# Fail on findings at these severities. Extra trivy flags (e.g. --skip-db-update
# when offline) go in TRIVY_FLAGS.
TRIVY_SEVERITY ?= HIGH,CRITICAL
TRIVY_FLAGS ?=
TRIVY_SKIP_DIRS = .venv .ci venv .venv-wan node_modules .npm-cache build dist projects output pipeline corpus music_library .backlot .pytest_cache

# The full check for one interpreter: the environment make selects (see VENV_DIR).
ci: install-dev
	"$(RUN_PYTHON)" -m pip check
	@$(MAKE) --no-print-directory lint
	@$(MAKE) --no-print-directory format-check
	@$(MAKE) --no-print-directory test
	@$(MAKE) --no-print-directory verify-package

# `make ci` on Python 3.11-3.15, each in a fresh venv under $(CI_DIR), then the
# Python 3.10 floor check. Missing interpreters come from uv when it is installed.
ci-matrix:
	@CI_DIR="$(CI_DIR)" scripts/local_ci.sh matrix $(CI_PYTHONS); status=$$?; \
	CI_DIR="$(CI_DIR)" scripts/local_ci.sh floor || status=1; exit $$status

# The built wheel advertises Requires-Python >=3.11 and pip on Python 3.10 refuses it.
check-python-floor:
	@CI_DIR="$(CI_DIR)" scripts/local_ci.sh floor

# The gpu and tts extras on Python 3.11-3.15 in fresh venvs (several GB of PyTorch).
# On Linux without a GPU: make ci-extras GPU_EXTRA_INDEX=https://download.pytorch.org/whl/cpu
ci-extras:
	@CI_DIR="$(CI_DIR)" GPU_EXTRA_INDEX="$(GPU_EXTRA_INDEX)" scripts/local_ci.sh extras $(CI_PYTHONS)

# Secrets (gitleaks: git history in a git checkout, the working tree otherwise),
# then trivy over the repository: secrets, misconfigurations and lockfile
# vulnerabilities. Release workflows, if any, get actionlint and zizmor.
security:
	@command -v gitleaks >/dev/null 2>&1 || { echo "ERROR: gitleaks not found (brew install gitleaks)"; exit 1; }
	@command -v trivy >/dev/null 2>&1 || { echo "ERROR: trivy not found (brew install trivy)"; exit 1; }
	@if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then \
		echo "==> gitleaks: git history"; gitleaks git --redact --no-banner -v .; \
	else \
		echo "==> gitleaks: working tree (not a git checkout)"; gitleaks dir --redact --no-banner -v .; \
	fi
	@echo "==> trivy: repository"
	trivy fs --quiet --scanners vuln,secret,misconfig --severity $(TRIVY_SEVERITY) --exit-code 1 \
		--ignorefile .trivyignore.yaml $(foreach dir,$(TRIVY_SKIP_DIRS),--skip-dirs $(dir)) $(TRIVY_FLAGS) .
	@if ls .github/workflows/*.yml .github/workflows/*.yaml >/dev/null 2>&1; then \
		echo "==> actionlint and zizmor: .github/workflows"; actionlint && zizmor .github/workflows; \
	else \
		echo "==> No GitHub workflows to lint."; \
	fi

# Dependency audit of the environment make selects: pip check, then trivy over
# every installed distribution (including the packages pip bundles).
audit: ensure-venv
	@command -v trivy >/dev/null 2>&1 || { echo "ERROR: trivy not found (brew install trivy)"; exit 1; }
	"$(RUN_PYTHON)" -m pip check
	@echo "==> trivy: installed packages (findings only)"
	trivy rootfs --quiet --scanners vuln --severity $(TRIVY_SEVERITY) --exit-code 1 --table-mode detailed \
		--ignorefile .trivyignore.yaml $(TRIVY_FLAGS) "$$("$(RUN_PYTHON)" -c 'import sys; print(sys.prefix)')"
	@echo "==> No $(TRIVY_SEVERITY) vulnerabilities in installed packages."

hooks:
	@git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "ERROR: not a git checkout; run git init first."; exit 1; }
	@command -v pre-commit >/dev/null 2>&1 || { echo "ERROR: pre-commit not found (brew install pre-commit)"; exit 1; }
	pre-commit install --hook-type pre-commit --hook-type pre-push

# ---- Cleaning ----
# Both run scripts/clean.py with BASE_PYTHON (from PATH), not RUN_PYTHON, so they
# work without a venv and clean-all can delete it. Neither touches .env, the workspace data
# (projects/, output/, music_library/, ...) or anything outside the checkout.

# Bytecode, tool caches (pytest, ruff, mypy, Backlot thumbnails, npm), coverage
# output and packaging output (build/, dist/, *.egg-info). Environments stay.
clean: check-base-python
	@"$(BASE_PYTHON)" scripts/clean.py --venv-dir "$(VENV_DIR)" --ci-dir "$(CI_DIR)"

# `make clean`, plus $(VENV_DIR), $(CI_DIR) and node_modules/, then a fresh `make setup`.
clean-all: check-base-python
	@"$(BASE_PYTHON)" scripts/clean.py --all --venv-dir "$(VENV_DIR)" --ci-dir "$(CI_DIR)"
	@$(MAKE) --no-print-directory setup

check-base-python:
	@[ -n "$(BASE_PYTHON)" ] || { echo "ERROR: no python executable found (python$(PYTHON_VERSION), python3 or python)."; exit 1; }


# -----------------------------------------------------------------------------
# GitHub — CLI auth, local repo init, gh repo create, push (override as needed)
# -----------------------------------------------------------------------------

GITHUB_ORG  ?= devsolux
GITHUB_REPO ?= storytold-video-studio
GITHUB_FULL ?= $(GITHUB_ORG)/$(GITHUB_REPO)
# Fallback if you add origin by hand instead of gh repo create:
GIT_REMOTE_SSH ?= git@github.com:$(GITHUB_FULL).git

.PHONY: git-check github-check github-auth git-init git-main github-initial-commit \
	github-repo-create github-remote-ssh github-verify github-pull github-push github-bootstrap

git-check:
	@command -v git >/dev/null 2>&1 || { echo "error: git is required"; exit 1; }

github-check: git-check
	@command -v gh >/dev/null 2>&1 || { echo "error: GitHub CLI (gh) is required — https://cli.github.com"; exit 1; }

# Interactive: authenticate gh with GitHub (run once per machine)
github-auth: github-check
	gh auth login

git-init:
	@if test -d .git; then \
		echo "Git repository already initialized (.git exists)."; \
	else \
		git init -b main; \
		echo "Initialized empty Git repository (branch: main)."; \
	fi

# Ensure current branch is named main (no-op if already main)
git-main:
	@git rev-parse --git-dir >/dev/null 2>&1 || { echo "error: not a git repository (run: make git-init)"; exit 1; }
	@BRANCH=$$(git symbolic-ref --short HEAD 2>/dev/null || true); \
	if [ -z "$$BRANCH" ]; then \
		git symbolic-ref HEAD refs/heads/main && echo "Default branch set to main (no commits yet)."; \
	elif [ "$$BRANCH" != "main" ]; then \
		git branch -M main && echo "Renamed branch to main."; \
	else \
		echo "Already on branch main."; \
	fi

# First commit only when there is no history yet
github-initial-commit:
	@git rev-parse --git-dir >/dev/null 2>&1 || { echo "error: not a git repository (run: make git-init)"; exit 1; }
	@if git rev-parse HEAD >/dev/null 2>&1; then \
		echo "Repository already has commits; skipping initial commit."; \
	else \
		git add -A && \
		if git diff --cached --quiet; then \
			echo "Nothing staged to commit; add files or adjust .gitignore, then commit manually."; \
			exit 1; \
		fi && \
		git commit -m "Initial commit" && \
		echo "Created initial commit."; \
	fi

# Create public repo on GitHub and set origin (skips if origin already exists)
github-repo-create: github-check
	@if git remote get-url origin >/dev/null 2>&1; then \
		echo "Remote origin already exists:"; \
		git remote -v; \
		echo "Skipping gh repo create. Run: make github-push"; \
	else \
		gh repo create $(GITHUB_FULL) --public --source=. --remote=origin --push; \
	fi

# Optional: add SSH remote by hand (only if origin is missing)
github-remote-ssh: github-check
	@if git remote get-url origin >/dev/null 2>&1; then \
		echo "Remote origin already set:"; git remote -v; exit 1; \
	fi
	git remote add origin "$(GIT_REMOTE_SSH)"
	@echo "Added origin $(GIT_REMOTE_SSH) — run: git push -u origin main"

github-verify:
	@echo "=== git remote -v ==="
	@git remote -v
	@echo ""
	@echo "=== git branch ==="
	@git branch -a

# Fetch origin/main and update the local main branch only when GitHub has a newer commit.
# - Same commit: no-op.
# - Local commits ahead of origin/main: no-op; use github-push when ready.
# - Remote commits ahead of local main: fast-forward only.
# - Diverged history or a dirty worktree during an update: stop without changing files.
github-pull: git-check
	@git rev-parse --git-dir >/dev/null 2>&1 || { echo "error: not a git repository"; exit 1; }
	@git remote get-url origin >/dev/null 2>&1 || { echo "error: no origin remote (run: make github-repo-create or github-remote-ssh)"; exit 1; }
	@BRANCH=$$(git symbolic-ref --quiet --short HEAD 2>/dev/null || true); \
	if [ "$$BRANCH" != "main" ]; then \
		echo "error: github-pull expects branch main (current: $${BRANCH:-detached})"; \
		exit 1; \
	fi
	@# Guard against a stale lock left by an interrupted git operation.
	@if test -f .git/index.lock; then \
		echo "warning: found .git/index.lock; removing stale lock"; \
		rm -f .git/index.lock; \
	fi
	@git fetch origin main
	@REMOTE=$$(git rev-parse --verify refs/remotes/origin/main 2>/dev/null || true); \
	LOCAL=$$(git rev-parse --verify HEAD 2>/dev/null || true); \
	if [ -z "$$REMOTE" ]; then \
		echo "No commit found on origin/main; nothing to pull."; \
	elif [ -z "$$LOCAL" ]; then \
		if [ -n "$$(git status --porcelain)" ]; then \
			echo "error: local repository has no commit and the worktree is not clean; refusing to overwrite files"; \
			exit 1; \
		fi; \
		git checkout -B main origin/main && \
		echo "Updated main to remote commit $$REMOTE."; \
	elif [ "$$LOCAL" = "$$REMOTE" ]; then \
		echo "Already up to date ($$LOCAL); no committed change on GitHub."; \
	elif git merge-base --is-ancestor "$$REMOTE" "$$LOCAL"; then \
		echo "Local main contains origin/main and has committed changes; nothing to pull."; \
	elif git merge-base --is-ancestor "$$LOCAL" "$$REMOTE"; then \
		if [ -n "$$(git status --porcelain)" ]; then \
			echo "error: origin/main has a newer commit, but the worktree is not clean; commit or stash local changes first"; \
			exit 1; \
		fi; \
		git merge --ff-only origin/main && \
		echo "Updated main: $$LOCAL -> $$REMOTE"; \
	else \
		echo "error: local main and origin/main have diverged; resolve with an explicit merge or rebase"; \
		exit 1; \
	fi

# Stages all changes, commits with message = short local datetime (YYYYMMDD-HHMMSS) if needed, then pushes.
# Custom message: make github-push GITHUB_COMMIT_MSG='wip'
GITHUB_COMMIT_MSG ?=

github-push: github-check
	@git rev-parse --git-dir >/dev/null 2>&1 || { echo "error: not a git repository"; exit 1; }
	@git remote get-url origin >/dev/null 2>&1 || { echo "error: no origin remote (run: make github-repo-create or github-remote-ssh)"; exit 1; }
	@# Guard against a stale lock left by an interrupted git operation.
	@if test -f .git/index.lock; then \
		echo "warning: found .git/index.lock; removing stale lock"; \
		rm -f .git/index.lock; \
	fi
	@STAMP=$$(date +%Y%m%d-%H%M%S); \
	git add -A; \
	if git diff --cached --quiet; then \
		echo "No changes to commit; pushing."; \
	else \
		if [ -n "$(GITHUB_COMMIT_MSG)" ]; then \
			git commit -m "$(GITHUB_COMMIT_MSG)" && echo "Committed (custom message)."; \
		else \
			git commit -m "$$STAMP" && echo "Committed: $$STAMP"; \
		fi; \
	fi
	git push -u origin main

# Full flow (sequential — safe with make -j): init → main → commit → gh create → verify
github-bootstrap:
	@$(MAKE) github-check
	@$(MAKE) git-init
	@$(MAKE) git-main
	@$(MAKE) github-initial-commit
	@$(MAKE) github-repo-create
	@$(MAKE) github-verify