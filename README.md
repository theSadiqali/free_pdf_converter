# Free PDF Converter

A free, privacy-friendly online PDF converter. Turn **images**, **Word
documents**, and **rich text** into PDF — no signup, no tracking, and your
files are deleted automatically shortly after conversion.

Live features:

- **Image → PDF** — JPG, PNG, BMP → single PDF, each image auto-fitted
  proportionally to an A4 page
- **Word → PDF** — `.docx` → PDF (text content preserved)
- **Text → PDF** — rich-text editor (Quill) → formatted PDF
- **SEO landing pages** — `/image-to-pdf`, `/word-to-pdf`
- **PWA-ready** — manifest + icons included
- **Rate limiting** — per-IP limits via `slowapi`
- **Auto cleanup** — uploads and generated PDFs deleted after ~20 minutes

---

## Table of contents

- [Quick start](#quick-start)
- [Usage](#usage)
- [API reference](#api-reference)
- [Limits & policies](#limits--policies)
- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [Configuration](#configuration)
- [Deployment](#deployment)
- [SEO & related links](#seo--related-links)
- [Troubleshooting](#troubleshooting)

---

## Quick start

### Prerequisites

- Python 3.10+
- pip

### Install & run

```bash
git clone https://github.com/theSadiqali/free_pdf_converter.git
cd free_pdf_converter

python3 -m venv .venv          # optional but recommended
source .venv/bin/activate      # Windows: .venv\Scripts\activate

pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open **http://localhost:8000** — the converter UI loads with three cards:
Image → PDF, Word → PDF, Text → PDF.

### Verify

```bash
curl http://localhost:8000/                 # HTML UI
curl http://localhost:8000/image-to-pdf     # SEO landing page
```

---

## Usage

### Image → PDF

1. In the **Image → PDF** card, drag & drop images onto the drop zone
   (or click to browse). Multiple files are supported.
2. Click **Convert** — a progress bar shows upload status.
3. `images.pdf` downloads automatically when conversion completes.

Accepted formats: `.png`, `.jpg`, `.jpeg`, `.bmp`.

> Each image is placed on its own A4 page, scaled **proportionally** to fit
> within 0.5" margins — aspect ratio is preserved, no stretching.

### Image compression & PDF size

There is no separate "compress image" mode — compression happens
implicitly during conversion:

- **Format normalization** — every input is decoded by PIL and re-encoded
  as **JPEG (quality 75)** regardless of source format. PNG screenshots
  with lots of flat color may not shrink as much as photos.
- **Auto-fit scaling** — each image is scaled down to fit an A4 page with
  0.5" margins. A 4000×3000 photo becomes ~523×392 pt on the page, which
  dramatically reduces rendered size.
- **One image per page** — no tiling or duplication, so page count = image
  count.

Practical tips for small output PDFs:

- Prefer **JPG** sources over PNG for photos (PNG stays lossless-ish and
  produces larger PDFs).
- Crop/brochure screenshots tightly before uploading — less empty space,
  fewer pixels.
- Very wide images (payment-plan tables) are fit by width and can become
  small — split them into two images instead of one panorama.
- Keep batches reasonable; 20 brochure pages ≈ 20 PDF pages.

> Downstream note: when this PDF is uploaded to Milkiyat's project form,
> the platform runs its own optimization (`pdf_brochure_optimize`) —
> pdf-lib metadata stripping first, then pdf.js rasterization down to a
> hard **1.5 MB** wire ceiling. Our converter output is always a valid
> unencrypted `%PDF-`, so it passes their magic-byte validation cleanly.

### Word → PDF

1. Drop a `.docx` file onto the **Word → PDF** card.
2. Click **Convert** → `document.pdf` downloads.

> Only paragraph text is extracted — images, charts, tables, and complex
> formatting inside the DOCX are not preserved.

### Text → PDF

1. Type or paste content into the **Text → PDF** rich-text editor
   (supports headings, bold/italic, lists).
2. Click **Convert** → `text.pdf` downloads.

---

## API reference

All conversion endpoints are `POST`, accept `multipart/form-data`, return a
PDF binary (`application/pdf`), and are rate-limited per IP.

### `POST /convert/image`

Convert one or more images into a single PDF (one image per A4 page).

| Field | Type | Required | Notes |
|---|---|---|---|
| `files` | file[] | yes | PNG/JPG/JPEG/BMP, multiple allowed |

```bash
curl -X POST http://localhost:8000/convert/image \
  -F "files=@page1.jpg" \
  -F "files=@page2.png" \
  -o images.pdf
```

Errors: `400 No images uploaded` · `413 File too large` · `429 Too many requests`

### `POST /convert/docx`

Convert a Word document to PDF.

| Field | Type | Required | Notes |
|---|---|---|---|
| `file` | file | yes | Must end in `.docx` |

```bash
curl -X POST http://localhost:8000/convert/docx \
  -F "file=@document.docx" \
  -o document.pdf
```

Errors: `400 Invalid file` · `413 File too large` · `429 Too many requests`

### `POST /convert/text`

Convert HTML-ish rich text to PDF. The `content` field accepts HTML produced
by the Quill editor (`h1`, `h2`, `p`, `ul`/`li` are styled; other tags are
stripped to text).

| Field | Type | Required | Notes |
|---|---|---|---|
| `content` | string (form field) | yes | HTML fragment |

```bash
curl -X POST http://localhost:8000/convert/text \
  -F "content=<h1>Title</h1><p>Hello <b>world</b></p>" \
  -o text.pdf
```

Errors: `400 No content provided` · `413 File too large` · `429 Too many requests`

### Pages

| Route | Purpose |
|---|---|
| `GET /` | Main converter UI |
| `GET /image-to-pdf` | SEO landing page |
| `GET /word-to-pdf` | SEO landing page |
| `GET /static/*` | CSS, manifest, PWA icons |

---

## Limits & policies

| Limit | Value | Where enforced |
|---|---|---|
| Max upload size | **50 MB** (per request, `Content-Length`) | `check_upload_size` middleware |
| Image conversions | **5/minute** per IP | `slowapi` on `/convert/image` |
| DOCX conversions | **5/minute** per IP | `slowapi` on `/convert/docx` |
| Text conversions | **10/minute** per IP | `slowapi` on `/convert/text` |
| File retention | **~20 minutes** | `cleanup_old_files` + startup cleanup |

- 429 responses return plain text: `Too many requests, slow down.`
- 413 responses return: `File too large`
- `uploads/` and `outputs/` directories are created automatically and are
  git-ignored via `.gitignore`.

---

## How it works

```
Browser (index.html + Quill editor)
   │  drag & drop / paste → FormData → XMLHttpRequest (progress bar)
   ▼
FastAPI routes (app/main.py)
   ├── /convert/image → PIL opens each image → JPEG temp file
   │                    → ReportLab draws each on A4 (auto-fit) → PDF
   ├── /convert/docx  → python-docx extracts paragraphs
   │                    → ReportLab Paragraph flow → PDF
   └── /convert/text  → BeautifulSoup parses HTML → ReportLab
                        Paragraph/ListFlowable → PDF
   ▼
outputs/{uuid}.pdf → FileResponse download
   ▼
cleanup_old_files() deletes uploads/outputs older than 20 min
```

Key implementation notes:

- `RLImage` receives computed point dimensions so images scale
  proportionally (`min(avail_w/w, avail_h/h)`), preserving aspect ratio.
- DOCX conversion is **text-only** — formatting beyond plain paragraphs is
  not carried over.
- Text conversion only renders `h1`, `h2`, `p`, and `ul/li`; everything
  else falls back to plain text.
- Rate-limit decorator order matters: `@limiter.limit` sits **below**
  `@app.post` so the route signature stays `(request, ...)`.

---

## Project structure

```
free_pdf_converter/
├── app/
│   ├── main.py          # FastAPI app: routes, middleware, cleanup, startup
│   └── utils.py         # Legacy standalone conversion helpers (unused by routes)
├── templates/
│   ├── index.html       # Main converter UI (drag & drop + Quill + XHR progress)
│   ├── seo.html         # Shared template for SEO landing pages
│   └── partials/
│       └── related_links.html  # Contextual outbound links (single source of truth)
├── static/
│   ├── style.css        # (reserved)
│   ├── manifest.json    # PWA manifest
│   └── icon-192.png / icon-512.png
├── requirements.txt
├── render.yaml          # Render.com deployment config
├── .gitignore
└── README.md
```

Runtime directories (auto-created, git-ignored):

- `uploads/` — temp images + uploaded docx files
- `outputs/` — generated PDFs

---

## Configuration

### Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `PORT` | `8000` | Port for `uvicorn` when run as `__main__` |

No secrets or API keys are required — the app is fully self-contained.

### Dependencies (`requirements.txt`)

| Package | Used for |
|---|---|
| `fastapi`, `uvicorn[standard]` | Web framework + ASGI server |
| `python-multipart` | File upload parsing |
| `pillow` | Image decode/convert (image → PDF) |
| `python-docx` | DOCX paragraph extraction |
| `reportlab` | PDF generation (platypus flowables) |
| `beautifulsoup4` | HTML parsing for text → PDF |
| `slowapi` | Per-IP rate limiting |
| `jinja2` | Template rendering (via FastAPI) |
| `PyPDF2` | PDF utilities (currently unused by routes) |

---

## Deployment

### Render.com (configured)

`render.yaml` defines the service — connect the repo on Render and it
auto-deploys on push to `main`.

### Any ASGI host / VPS

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

For production behind a proxy, ensure the proxy forwards `Content-Length`
correctly (the 50 MB middleware depends on it) and set reasonable proxy
timeouts for large uploads.

### Docker (example)

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## SEO & related links

### The backlink strategy

This site and [milkiyat.com](https://milkiyat.com) are part of the same
property network. The converter is the **utility asset** that earns organic
traffic ("image to pdf", "payment plan to pdf" queries); the contextual
links on every page route that relevance — and link equity — to Milkiyat's
project ranking pages:

```
User searches "convert payment plan brochure to pdf"
   │
   ▼
free_pdf_converter (this site) — ranks for converter intent
   │  converts brochure images → PDF
   ▼
User uploads PDF to their Milkiyat project form (payment_plan_pdf_url)
   │
   ▼
Contextual links on every page point back to Milkiyat:
   • /projects/islamabad          → city ranking page
   • /projects                    → master ranking page
```

The link placement is deliberately **contextual, not footer-stuffed**: the
"Share property documents as PDF" section ties the tool's real use case
(payment-plan brochures → PDF → project upload) to property research, which
is what makes the links look natural to users and crawlers.

### Implementation

`templates/partials/related_links.html` is a Jinja include rendered on
every page (`/`, `/image-to-pdf`, `/word-to-pdf`):

- `https://milkiyat.com/projects/islamabad` — *Islamabad property projects
  with installment payment plans*
- `https://milkiyat.com/projects` — *Browse all verified projects and
  payment plans on Milkiyat*
- `https://milkiyat.com/projects/islamabad/park-view-city-islamabad` —
  *Park View City Islamabad — payment plans & unit details* (featured)
- `https://milkiyat.com/projects/islamabad/citadel-one-3-…` —
  *Citadel One Blue Area — high-rise payment plan breakdown* (featured)

Project pages are framed under a "Recently featured" sub-list so they read
as examples, not a link dump.

**To change anchors or targets, edit only
`templates/partials/related_links.html`** — both templates pick it up
automatically.

### SEO rules we follow

- Anchors are **descriptive, not exact-match** — safer against spam
  policies and more clickable for users.
- Links are **dofollow** — Milkiyat is a related property of the same
  owner, so equity should flow.
- The partial renders on **all pages** for a consistent sitewide signal,
  but the copy frames it as a use case rather than a link list.
- Ranking pages get the primary contextual links; individual project pages
  appear under "Recently featured" — rotate these as listings change so
  anchors never point at dead projects.

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `413 File too large` | Request `Content-Length` > 50 MB — split files or raise `MAX_UPLOAD_SIZE` in `main.py` |
| `429 Too many requests` | Per-IP rate limit hit — wait ~1 minute; limits are per-endpoint |
| `400 Invalid file` (docx) | File doesn't end in `.docx` — rename or re-export |
| Empty/garbled PDF from DOCX | Only paragraph text is extracted — complex docs lose formatting/images |
| Uploaded file never cleaned | Files older than ~20 min are removed on each conversion + at startup |
| Template error on `/image-to-pdf` | `templates/` path is relative — run uvicorn from repo root |
| Rate limiter not working | `app.state.limiter = limiter` must be set (already done in `main.py`) |

---

## Development notes

- Run with `--reload` for auto-reload during development.
- `app/utils.py` contains older standalone helpers — the live routes in
  `main.py` do not use it; safe to ignore or refactor later.
- `PyPDF2` is in requirements but unused — kept for future PDF-merge
  features.
- No test suite yet — verify changes manually via the three converter
  cards or the curl examples above.

## License

Private repository — all rights reserved.
