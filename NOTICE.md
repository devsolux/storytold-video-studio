# Notices and provenance

## Third-party material adopted into this repository

### Storytold (MIT)

Native app catalog data, launch rules, binary identities, app reference cards and workspace staging
logic are adopted from **Storytold** — https://github.com/devsolux/storytold, release **v1.6.14**,
commit `3a73a7edc8d0600cb13e11787c19030df4b023ed` (reviewed 2026-12-17, when main was one commit
ahead with release bookkeeping that is not included). The ported launch-rule and workspace code
is unchanged from v1.6.13.

| Here | Upstream source |
|---|---|
| `src/storytold_video/resources/native/native_apps.json` | `config/apps.json`, `config/releases.json`, binary SHA-256 values from `config/signatures.json` at released tags, launch-rule constants from `storytold_tools/catalog.py` |
| `src/storytold_video/native/catalog.py` | launch and version rules of `storytold_tools/catalog.py` (ported) |
| `src/storytold_video/native/registration.py`, `src/storytold_video/native/eligibility.py` | registration reading and observation model of `storytold_tools/doctor.py` / `configuration.py` (ported, passive only) |
| `src/storytold_video/native/workspace.py` | `storytold_tools/workspace.py` and helpers in `storytold_tools/common.py` (ported; differences listed in the module docstring) |
| `skills/native/apps/*.md`, `skills/native/{safety,single-app,cross-app-handoff}.md` | `skills/craft/references/...` (generated copies with a provenance header) |

Storytold's MIT license text:

```
MIT License

Copyright (c) 2026 devsolux

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

storytold-video has no runtime dependency on Storytold's plugin, CLI, installer, skills or private
state, and uses no third-party native-app launcher, forwarding server or alternate catalog.
