# Publish Director — Talking Head Pipeline

## When to Use

You have a render report with the final video. Your job is to prepare metadata, thumbnails, and an export package for publishing. Publish only an export whose render report says `verified` (FilmCraft export checked by `video_compose` `verify`); anything else goes back to compose.

## Prerequisites

| Layer | Resource | Purpose |
|-------|----------|---------|
| Schema | `src/storytold_video/schemas/artifacts/publish_log.schema.json` | Artifact validation |
| Prior artifacts | Render report, Final review, Brief | Video file and context |
| Tools | `export_bundle`, `frame_sampler` | Package and thumbnail frame |

## Process

### Step 1: Generate Metadata

Create platform-specific metadata:
- **Title**: Based on the brief's title and hook
- **Description**: Summary of the content with relevant keywords
- **Tags**: Derived from brief's key_points
- **Chapters**: From script section timestamps

### Step 2: Thumbnail Concept

Describe or generate a thumbnail:
- Extract a compelling frame from the export with `frame_sampler` (or FilmCraft `render_frame` on the saved project)
- Add text overlay concept (title or key stat)

### Step 3: Package Export

Create the export directory with `export_bundle` (video path, title, description, tags, chapters, subtitles path for a sidecar, thumbnail concept):
- Video file
- Metadata JSON
- Description text file
- Chapter markers
- Sidecar captions (if the edit chose `sidecar`)
- Thumbnail concept

### Step 4: Build Publish Log

Document the publish event with platform, status (draft), and export path.

### Step 5: Self-Evaluate

| Criterion | Question |
|-----------|----------|
| **Metadata quality** | Is the title compelling and description informative? |
| **Completeness** | Is the export package complete? |

### Step 6: Submit

Validate the publish_log against the schema and persist via checkpoint.

---

## Gate Reminder (Binding)

This stage gates on human approval (`human_approval_default: true`). After review passes:
checkpoint with `status="awaiting_human"`, present the summary (the Backlot board renders
the artifact), and **END YOUR TURN**. Do not start the next stage in the same response.
Approval is per-gate — an earlier "go ahead" does not cover this gate.
