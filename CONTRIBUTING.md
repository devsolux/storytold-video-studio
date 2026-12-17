# Contributing to storytold-video

Thank you for improving storytold-video. We do not require a Contributor License Agreement (CLA), Developer Certificate of Origin sign-off, or any separate contribution contract.

By submitting a pull request, you confirm that you have the right to contribute its contents.
Contributions must be compatible with the repository's [MIT License](LICENSE),
and accepted contributions are available under that license.

Please keep pull requests focused and include tests when behavior changes.

## Local checks

CI runs on your machine, not on GitHub Actions. Run the checks before you push:

| Command | What it does |
|---------|--------------|
| `make ci` | `make install-dev`, `pip check`, `make lint`, `make format-check`, `make test` and `make verify-package` in the environment make selects |
| `make lint` | `compileall` and `ruff check` (`make lint-fix` applies ruff's safe fixes) |
| `make format` | Formats the Python sources with ruff (`make format-check` only reports) |
| `make ci-matrix` | `make ci` on Python 3.11 through 3.15, each in a fresh venv under `.ci/`, then checks that the wheel advertises `Requires-Python: >=3.11` and that pip on Python 3.10 refuses it |
| `make ci-extras` | Installs the `gpu` and `tts` extras on each Python in fresh venvs and imports them (several GB). On Linux without a GPU add `GPU_EXTRA_INDEX=https://download.pytorch.org/whl/cpu` |
| `make security` | gitleaks (git history, or the working tree outside a git checkout) and `trivy fs` (secrets, misconfigurations, lockfile vulnerabilities) |
| `make audit` | `pip check` and a trivy vulnerability scan of every installed package |
| `make dist` | Builds the host plugin ZIP (`dist/storytold-video-<version>-plugin.zip`) and a local marketplace in `dist/marketplace/`, each verified from a fresh extraction ([`docs/PLUGIN_DISTRIBUTION.md`](docs/PLUGIN_DISTRIBUTION.md)) |
| `make release` | From a clean git revision (`TAG=v<version>` also checks the tag): lint, format-check, test, `make dist`, then `dist/release/<version>/` with the ZIP, `SHA256SUMS` and `release.json`. Never overwrites a bundle with different bytes |
| `make clean` | Removes caches and build output; `make clean-all` also removes `.venv`, `.ci/` and `node_modules/` and runs `make setup`. Both keep `.env`, the workspace and `dist/release/` |
| `make hooks` | Installs the git hooks from `.pre-commit-config.yaml`: ruff's safe fixes, ruff format, lint and gitleaks on commit; tests, `make security` and `make audit` on push |

Ruff's settings are in `pyproject.toml` (`[tool.ruff]`: 100-character lines, Python files only; code
examples in Markdown are left as written). The linter checks pyflakes and pycodestyle errors, import
order, Python 3.11 idioms (pyupgrade) and bugbear (`[tool.ruff.lint]`). When a ruff hook changes a
file, the commit stops: review and stage the change, then commit again.

`make ci-matrix` gets missing interpreters from [uv](https://docs.astral.sh/uv/) when it is installed; pass
`CI_PYTHONS="3.12 3.13"` to run a subset. The security targets need gitleaks, trivy and pre-commit
(`brew install gitleaks trivy pre-commit`). Trivy fails on HIGH and CRITICAL findings
(`TRIVY_SEVERITY`); reviewed exceptions live in `.trivyignore.yaml` and `.gitleaks.toml`, each with
its reason. `.ci/` holds the matrix venvs and logs and can be deleted at any time.

GitHub Actions is reserved for release and deployment workflows (version tags or manual dispatch).
If you add one under `.github/workflows/`, `make security` also runs actionlint and zizmor on it.
