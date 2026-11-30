# Free PDF Converter

A lightweight, privacy-first web utility that converts **images**, **Word documents**, and **rich text** into clean PDFs. Built with FastAPI and ReportLab, it requires no user accounts, runs without analytics tracking, and automatically purges uploaded and generated files after 20 minutes.

## Core Capabilities

- **Image to PDF:** Batch-converts `.jpg`, `.jpeg`, `.png`, and `.bmp` files into a single PDF, proportionally scaling each image to fit an A4 page within 0.5-inch margins.
- **Word to PDF:** Extracts paragraph text from `.docx` files and renders clean, paginated PDF documents.
- **Rich Text to PDF:** Integrates a browser-based Quill editor to convert formatted text (`h1`, `h2`, `p`, and lists) directly into PDF.
- **Ephemeral File Lifecycle:** Automated cleanup routines purge temporary files from disk roughly 20 minutes after creation and on application startup.
- **Abuse Protection:** Enforces per-IP rate limiting via `slowapi` and a strict 50 MB request payload ceiling.
- **PWA & SEO Ready:** Includes web manifest configuration, app icons, and dedicated landing routes (`/image-to-pdf`, `/word-to-pdf`).

---

## Table of Contents

- [Quick Start](#quick-start)
- [Usage & Optimization](#usage--optimization)
- [API Reference](#api-reference)
- [Rate Limits & Retention Policies](#rate-limits--retention-policies)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Configuration & Dependencies](#configuration--dependencies)
- [Deployment](#deployment)
- [Content & Internal Linking Strategy](#content--internal-linking-strategy)
- [Troubleshooting](#troubleshooting)

---

## Quick Start

### Prerequisites

- Python 3.10 or higher
- `pip`

### Local Installation

1. **Clone the repository and navigate to the project root:**

   ```bash
   git clone https://github.com/theSadiqali/free_pdf_converter.git
   cd free_pdf_converter
   ```

2. **Create and activate a virtual environment (recommended):**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate      # Windows: .venv\Scripts\activate
   ```

3. **Install dependencies and start the development server:**

   ```bash
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```

4. **Verify the installation:**

   Open `http://localhost:8000` in your browser to access the converter interface, or verify the endpoints via `curl`:

   ```bash
   curl -I http://localhost:8000/
   curl -I http://localhost:8000/image-to-pdf
   ```

---

## Usage & Optimization

### Image to PDF

1. Open the **Image → PDF** card and drag files onto the drop zone (or click to select multiple `.png`, `.jpg`, `.jpeg`, or `.bmp` files).
2. Click **Convert**. An upload progress bar tracks the request.
3. Once processed, `images.pdf` downloads automatically.

#### Compression & Sizing Behavior

Rather than exposing a separate compression toggle, the pipeline optimizes output size automatically during rendering:

- **Format Normalization:** All incoming images are decoded via Pillow (`PIL`) and re-encoded as **JPEG (quality 75)**.
- **Proportional A4 Scaling:** Each image is placed on its own A4 page and scaled proportionally (`min(avail_w/w, avail_h/h)`) to fit within 0.5-inch margins without stretching. For example, a `4000×3000` photo scales down to roughly `523×392` points on the page, significantly reducing the final binary footprint.
- **1:1 Page Mapping:** No tiling or duplication occurs; page count strictly matches the number of uploaded images.

#### Best Practices for Minimal File Size

- **Prefer `.jpg` over `.png` for photography:** PNG inputs with large flat-color regions retain higher byte footprints than standard JPEGs.
- **Crop whitespace prior to upload:** Tighter crops eliminate redundant pixel data.
- **Split ultra-wide panoramas:** Wide tables (such as real estate payment schedules) scale down to fit page width. Splitting wide layouts into two vertical segments preserves legibility.

> **Downstream Integration Note (Milkiyat):** Output files are guaranteed to be unencrypted, specification-compliant `%PDF-` binaries. When uploaded to Milkiyat's project intake form, the platform executes its own downstream pipeline (`pdf_brochure_optimize`), stripping metadata via `pdf-lib` and rasterizing via `pdf.js` to enforce a strict **1.5 MB** ceiling.

### Word to PDF

1. Drop a `.docx` file onto the **Word → PDF** card and click **Convert**.
2. The generated `document.pdf` downloads automatically.

> **Limitation:** Conversion extracts paragraph text only. Embedded images, charts, tables, and complex custom styles are omitted.

### Rich Text to PDF

1. Enter or paste content into the **Text → PDF** Quill editor (supports headings, bold, italic, and lists).
2. Click **Convert** to download `text.pdf`.

---

## API Reference

All conversion endpoints accept `POST` requests with `multipart/form-data`, return raw PDF binaries (`application/pdf`), and enforce per-IP rate limits.

### `POST /convert/image`

Merges one or more images into a multi-page A4 PDF.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `files` | `file[]` | Yes | One or more `.png`, `.jpg`, `.jpeg`, or `.bmp` files. |

```bash
curl -X POST http://localhost:8000/convert/image \
  -F "files=@page1.jpg" \
  -F "files=@page2.png" \
  -o images.pdf
```

**Error Responses:** `400 No images uploaded` · `413 File too large` · `429 Too many requests`

### `POST /convert/docx`

Converts a `.docx` file's paragraph text into a PDF.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `file` | `file` | Yes | A valid Word document ending in `.docx`. |

```bash
curl -X POST http://localhost:8000/convert/docx \
  -F "file=@document.docx" \
  -o document.pdf
```

**Error Responses:** `400 Invalid file` · `413 File too large` · `429 Too many requests`

### `POST /convert/text`

Renders an HTML fragment into a styled PDF. Supported tags (`h1`, `h2`, `p`, `ul`, `li`) are mapped to ReportLab flowables; unsupported tags are stripped to plain text.

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `content` | `string` | Yes | HTML string (typically generated by the Quill editor). |

```bash
curl -X POST http://localhost:8000/convert/text \
  -F "content=<h1>Project Overview</h1><p>Phase 1 delivery scheduled for <b>Q4</b>.</p>" \
  -o text.pdf
```

**Error Responses:** `400 No content provided` · `413 File too large` · `429 Too many requests`

### Web Routes

| Route | Description |
| --- | --- |
| `GET /` | Primary web application interface |
| `GET /image-to-pdf` | Dedicated landing page for image-to-PDF queries |
| `GET /word-to-pdf` | Dedicated landing page for Word-to-PDF queries |
| `GET /static/*` | Static assets, stylesheets, PWA manifest, and icons |

---

## Rate Limits & Retention Policies

| Policy | Threshold | Enforcement Mechanism |
| --- | --- | --- |
| **Max Payload Size** | `50 MB` per request | `check_upload_size` middleware (via `Content-Length`) |
| **Image Conversions** | `5 requests / minute` per IP | `slowapi` limiter on `/convert/image` |
| **DOCX Conversions** | `5 requests / minute` per IP | `slowapi` limiter on `/convert/docx` |
| **Text Conversions** | `10 requests / minute` per IP | `slowapi` limiter on `/convert/text` |
| **File Retention** | `~20 minutes` | `cleanup_old_files()` background check + startup purge |

- Exceeding rate limits returns `HTTP 429` (`Too many requests, slow down.`).
- Exceeding the 50 MB ceiling returns `HTTP 413` (`File too large`).
- Temporary `uploads/` and `outputs/` directories are generated at runtime and excluded from version control via `.gitignore`.

---

## Architecture

```text
Browser (index.html + Quill Editor)
   │  Drag & Drop / Paste ──▶ FormData ──▶ XMLHttpRequest (with upload progress)
   ▼
FastAPI Application (app/main.py)
   ├── /convert/image ──▶ Pillow decodes & converts to temp JPEG
   │                      ──▶ ReportLab scales proportionally onto A4 ──▶ PDF
   ├── /convert/docx  ──▶ python-docx extracts paragraph text
   │                      ──▶ ReportLab Paragraph flowables ──▶ PDF
   └── /convert/text  ──▶ BeautifulSoup sanitizes/parses HTML
                          ──▶ ReportLab Paragraph / ListFlowable ──▶ PDF
   ▼
outputs/{uuid}.pdf ──▶ FastAPI FileResponse
   ▼
cleanup_old_files() purges artifacts older than 20 minutes
```

### Implementation Notes

- **Decorator Ordering:** In `app/main.py`, `@limiter.limit(...)` must sit directly below `@app.post(...)` to preserve the `(request, ...)` function signature expected by `slowapi`.
- **Legacy Helpers:** `app/utils.py` contains early standalone conversion functions that are no longer invoked by live routes.

---

## Project Structure

```text
free_pdf_converter/
├── app/
│   ├── main.py                  # FastAPI routes, middleware, rate limiting, and cleanup
│   └── utils.py                 # Legacy standalone conversion helpers (unused)
├── templates/
│   ├── index.html               # Primary converter UI (Drag & Drop + Quill + XHR)
│   ├── seo.html                 # Shared template for SEO landing pages
│   └── partials/
│       └── related_links.html   # Single source of truth for contextual outbound links
├── static/
│   ├── style.css                # Reserved stylesheet
│   ├── manifest.json            # Progressive Web App manifest
│   ├── icon-192.png             # PWA icon (192x192)
│   └── icon-512.png             # PWA icon (512x512)
├── requirements.txt             # Python dependencies
├── render.yaml                  # Render.com infrastructure blueprint
├── .gitignore
└── README.md
```

---

## Configuration & Dependencies

### Environment Variables

The application is self-contained and requires no external API keys or database credentials.

| Variable | Default | Description |
| --- | --- | --- |
| `PORT` | `8000` | Listening port used by Uvicorn when executed directly |

### Dependencies (`requirements.txt`)

| Package | Role |
| --- | --- |
| `fastapi`, `uvicorn[standard]` | Web framework and ASGI server |
| `python-multipart` | Multipart form and file upload parsing |
| `pillow` | Image decoding and JPEG re-encoding |
| `python-docx` | `.docx` paragraph text extraction |
| `reportlab` | PDF layout engine and flowable generation |
| `beautifulsoup4` | HTML parsing for rich-text conversion |
| `slowapi` | Per-IP request rate limiting |
| `jinja2` | Server-side HTML templating |
| `PyPDF2` | Retained for planned PDF-merge capabilities (currently unused) |

---

## Deployment

### Render.com (Automated)

This repository includes a `render.yaml` blueprint. Connecting the repository to Render automatically configures the web service and triggers deployments on pushes to `main`.

### Generic ASGI Host / VPS

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

> **Reverse Proxy Note:** When running behind Nginx, Cloudflare, or an ALB, ensure the proxy preserves the incoming `Content-Length` header so the 50 MB upload middleware can evaluate request sizes accurately.

### Docker

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## Content & Internal Linking Strategy

This utility operates alongside [Milkiyat](https://milkiyat.com) as part of the same real estate ecosystem. While the converter captures organic search traffic for document utility queries (e.g., *"image to pdf"*, *"payment plan to pdf"*), contextual outbound links route relevant authority to Milkiyat's property directories:

```text
Organic Search ("convert payment plan brochure to pdf")
   │
   ▼
free_pdf_converter ──▶ User compiles brochure images into a single PDF
   │
   ▼
Milkiyat Intake    ──▶ User uploads PDF to project listing (payment_plan_pdf_url)
   │
   ▼
Contextual Links   ──▶ Routes link equity to Milkiyat ranking & project pages
```

### Maintenance & Guidelines

- **Single Source of Truth:** All outbound links live in `templates/partials/related_links.html`, which is included across `/`, `/image-to-pdf`, and `/word-to-pdf`. Update anchors or target URLs exclusively in this partial.
- **Contextual Framing:** Links are embedded within a *"Share property documents as PDF"* workflow section rather than a generic footer list, maintaining natural editorial relevance.
- **Link Equity & Anchors:** Links use descriptive, natural anchor text with standard `dofollow` attributes. Primary ranking pages (`/projects`, `/projects/islamabad`) receive top-level placement, while specific developments (such as Park View City Islamabad and Citadel One) appear under a *"Recently featured"* sub-list that should be rotated periodically as active listings change.

---

## Troubleshooting

| Issue | Likely Cause & Resolution |
| --- | --- |
| **`413 File too large`** | Request `Content-Length` exceeds 50 MB. Split the batch into smaller uploads or adjust `MAX_UPLOAD_SIZE` in `app/main.py`. |
| **`429 Too many requests`** | Per-IP rate limit triggered. Wait 60 seconds before retrying; limits are tracked independently per endpoint. |
| **`400 Invalid file` (DOCX)** | Uploaded file lacks a `.docx` extension. Legacy `.doc` formats are unsupported—re-save as `.docx`. |
| **Missing formatting in DOCX PDF** | By design, only plain paragraph text is extracted. Convert complex Word layouts to images first if visual fidelity is required. |
| **Residual files in `uploads/`** | Cleanup executes on startup and during subsequent conversion requests. Files older than ~20 minutes will clear on the next request cycle. |
| **`TemplateNotFound` error** | Jinja resolves `templates/` relative to the working directory. Always launch `uvicorn` from the repository root. |

---

## License

Proprietary — All rights reserved.
