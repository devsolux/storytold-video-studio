# Image Source Usage

> How to choose between local generation, admitted MCP generation, stock and native apps for
> stills, and how to use each effectively. Supplements `image-gen-usage.md` (prompt craft).

## Source Landscape

### Local generation (ranked by `image_selector`)

| Tool | Best For | Notes |
|------|----------|-------|
| `local_diffusion` | Offline, privacy-sensitive, free work | Slower; lower ceiling than large hosted models |
| `qwen_image_21` | Local generation **and edits**, native transparent background (RGBA) | Local GPU; good for cutout-ready assets |
| `comfyui_image` | Local GPU generation, custom ComfyUI workflows (any model the user's ComfyUI serves) | Needs a running ComfyUI server; pass `workflow_json`/`workflow_path` + `output_node` |

Weights not yet cached need a `model_download` approval at Execute.

### Remote generation (host MCP)

Host MCP capability `image_generation` (and `image_edit` for edits/compositing): an admitted MCP
server from the capability inventory, judged by the user's policies (`no_paid`, `local_only`,
`no_external_asset_transfer`, `fully_offline`; unknown cost is never free). Model choice is per
server. Paid use needs a `paid_mcp` approval; sending a user/reference image to it needs an
`external_asset_transfer` approval. Announce server, model, reason and sample vs batch first.

### Stock (search existing images)

| Tool | Best For |
|------|----------|
| `pexels_image` | High-quality photography, colour filtering |
| `pixabay_image` | Large library, category filtering, illustrations and vectors |

### Native apps (files handed to FilmCraft)

| App | Best For |
|-----|----------|
| VectorCraft | Diagrams, logos, text and stat cards (`draw_shape`, `draw_path`, `add_text`, `set_paint`, `export` SVG/PNG — card-documented, needs live confirmation) |
| PhotoCraft | Raster compositing, masks, cleanup of a chosen still |
| LightCraft | Development and grade of stills (`set_develop` / `apply_preset` / `export`) |

## Source Selection by Scene Type

| Scene Type | Primary | Why | Fallback |
|-----------|---------|-----|----------|
| **Real-world photo** (city, nature, people) | `pexels_image` | Real photos beat AI for realism | `pixabay_image` → generation |
| **Technical diagram** | VectorCraft | Structured, exact, editable | Generation with a diagram prompt (text unreliable) |
| **Abstract/conceptual illustration** | Generation (local or host MCP) | AI excels at custom concepts | Stock illustration (`pixabay_image`) |
| **Restyle / repaint of an existing image** | Edit-capable model (`qwen_image_21`, or host MCP `image_edit`) | Native edit flow | `comfyui_image` img2img workflow |
| **Multi-image merge / composite** | Host MCP `image_edit` with a compositing-capable model | Combines sources into one scene | PhotoCraft manual composite |
| **Logo or brand asset** | VectorCraft (supplied artwork) | Exact vectors | Vector/logo-capable generation model, then review |
| **Image with exact text/labels** | FilmCraft `graphics.newText` title or VectorCraft card | Verbatim copy | Strong-text-rendering model, verified letter by letter |
| **Complex multi-element composition** | Strong instruction-following model | Follows layout instructions | Split into layers and composite in PhotoCraft |
| **Hero image (key visual)** | Highest-quality admitted model or best local workflow | Sets the visual system | — |
| **Budget/free project** | `pexels_image` / `pixabay_image` | Free, immediate | `local_diffusion` / `qwen_image_21` |
| **Offline/air-gapped** | `local_diffusion`, `qwen_image_21`, `comfyui_image` | No network | — |

**Verbatim copy rule:** every generative model can hallucinate lettering. Business names, CTAs,
phone numbers and prices go in a FilmCraft `graphics.newText` title or a VectorCraft card placed on
FilmCraft V2 — never baked into a generated image.

## Cost-Quality Paths

Costs come from `estimate_cost`, the registry or the server's own reported cost — never from
memory. Present the path at proposal with the approvals it needs.

```
Premium   hero + key visuals from the best admitted model (paid_mcp approval);
          supporting stills from the same model or local; b-roll from stock
Standard  generated stills from one admitted model or local workflow; b-roll from stock
Budget    stock (pexels_image + pixabay_image); diagrams and cards in VectorCraft
Offline   local_diffusion / qwen_image_21 / comfyui_image; VectorCraft for diagrams
          (no network; slower, lower ceiling)
```

Use `generation_mode="edit"` when the task starts from an existing image, so only edit-capable
tools are ranked.

## Using the Image Selector

`image_selector` ranks **local** tools only. Rank first when choosing:

```python
result = image_selector.execute({
    "operation": "rank",
    "prompt": "aerial view of a modern data center",
    "width": 1920,
    "height": 1088
})
```

Generate locally, optionally restricted to certain local providers:

```python
result = image_selector.execute({
    "prompt": "server room interior, cool blue light",
    "allowed_providers": ["local_diffusion", "comfyui", "qwen_local"],
    "output_path": "projects/<id>/assets/images/scene-3.png"
})
```

When nothing local fits, the selector returns `success: false` with
`{"route": "host_mcp", "capability": "image_generation", ...}` (or `image_edit`). Then pick an
admitted server from the capability inventory, announce it, get the approvals above, and register
the returned file with its SHA-256 in `src/storytold_video/state/production_state.py`. Never silently switch to stock or
a lower tier — ask.

## Consistency Across Mixed Sources

Visual consistency is the challenge when stock and generated images share a video.

### Strategy: Grade Everything the Same Way
Grade stills in LightCraft (`set_develop` / `apply_preset`) before handoff, or grade the placed
clips in FilmCraft with the colour effect found live (`effects.list` → `effects.apply` /
`effects.setParam`; card-documented, needs live confirmation). One look for the whole video.

### Strategy: Match The Visual Identity, Not A Copied Prefix
When generating images, adapt the playbook's mood, palette, texture, and medium
into a short scene-specific anchor. When searching stock, filter for the same
emotional and visual qualities: color, lighting, environment, composition, era,
and texture. Use the playbook as a consistency source, not a script to paste.

### Strategy: Avoid Mixing Styles Within a Scene
Don't use a stock photo for one element and an AI illustration for another in the same scene.
Keep each scene internally consistent — all stock or all generated.
