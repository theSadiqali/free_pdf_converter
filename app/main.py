# ================= FINAL main.py =================
from fastapi import FastAPI, UploadFile, File, Form, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from typing import List
from PIL import Image
from reportlab.platypus import SimpleDocTemplate, Paragraph, Image as RLImage, Spacer, PageBreak, ListFlowable, ListItem
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from bs4 import BeautifulSoup
import os, uuid, time, shutil

from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# ---------------- APP SETUP ----------------
app = FastAPI(title="Free PDF Converter", description="Image, Word & Text to PDF")

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc):
    return PlainTextResponse("Too many requests, slow down.", status_code=429)

# ---------------- STATIC & TEMPLATES ----------------
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# ---------------- DIRECTORIES ----------------
UPLOAD_DIR = "uploads"
OUTPUT_DIR = "outputs"
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ---------------- MAX UPLOAD SIZE ----------------
# FastAPI default is unlimited, set 50MB limit
MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50 MB

@app.middleware("http")
async def check_upload_size(request: Request, call_next):
    if request.headers.get("content-length"):
        if int(request.headers["content-length"]) > MAX_UPLOAD_SIZE:
            return PlainTextResponse("File too large", status_code=413)
    return await call_next(request)

# ---------------- HOME ----------------
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

# ---------------- SEO LANDING PAGES ----------------
@app.get("/image-to-pdf", response_class=HTMLResponse)
def image_seo(request: Request):
    return templates.TemplateResponse(
        "seo.html",
        {
            "request": request,
            "title": "Image to PDF Converter – Free Online Tool",
            "description": "Convert JPG, PNG images to a single PDF online for free.",
        },
    )

@app.get("/word-to-pdf", response_class=HTMLResponse)
def word_seo(request: Request):
    return templates.TemplateResponse(
        "seo.html",
        {
            "request": request,
            "title": "Word to PDF Converter – Free DOCX to PDF",
            "description": "Convert Word documents to PDF instantly. No signup.",
        },
    )

# ---------------- IMAGE → PDF ----------------
@app.post("/convert/image")
@limiter.limit("5/minute")
async def image_to_pdf(request: Request, files: List[UploadFile] = File(...)):
    if not files:
        return PlainTextResponse("No images uploaded", status_code=400)

    job_id = str(uuid.uuid4())
    output_path = f"{OUTPUT_DIR}/{job_id}.pdf"

    images = []
    temp_files = []

    # Fit each image proportionally inside A4 with 0.5" margins
    page_w, page_h = A4
    margin = 0.5 * inch
    avail_w, avail_h = page_w - 2 * margin, page_h - 2 * margin

    # Save temp images for PDF
    for file in files:
        img = Image.open(file.file).convert("RGB")
        temp_path = f"{UPLOAD_DIR}/{uuid.uuid4()}.jpg"
        img.save(temp_path)
        temp_files.append(temp_path)

        w, h = img.size
        scale = min(avail_w / w, avail_h / h)
        images.append(RLImage(temp_path, width=w * scale, height=h * scale))

    story = []
    for img in images:
        story.append(img)
        story.append(PageBreak())

    pdf = SimpleDocTemplate(output_path, pagesize=A4)
    pdf.build(story)

    # Cleanup temp images
    for f in temp_files:
        os.remove(f)

    cleanup_old_files()
    return FileResponse(output_path, filename="images.pdf")

# ---------------- DOCX → PDF (TEXT ONLY) ----------------
@app.post("/convert/docx")
@limiter.limit("5/minute")
async def docx_to_pdf(request: Request, file: UploadFile = File(...)):
    if not file or not file.filename.endswith(".docx"):
        return PlainTextResponse("Invalid file", status_code=400)

    job_id = str(uuid.uuid4())
    input_path = f"{UPLOAD_DIR}/{job_id}.docx"
    output_path = f"{OUTPUT_DIR}/{job_id}.pdf"

    with open(input_path, "wb") as f:
        f.write(await file.read())

    from docx import Document
    doc = Document(input_path)

    styles = getSampleStyleSheet()
    story = []

    for p in doc.paragraphs:
        text = p.text.strip()
        if text:
            story.append(Paragraph(text, styles["Normal"]))
            story.append(Spacer(1, 8))

    pdf = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=1*inch,
        leftMargin=1*inch,
        topMargin=1*inch,
        bottomMargin=1*inch
    )
    pdf.build(story)

    cleanup_old_files()
    return FileResponse(output_path, filename="document.pdf")

# ---------------- TEXT → PDF ----------------
@app.post("/convert/text")
@limiter.limit("10/minute")
async def text_to_pdf(request: Request, content: str = Form(...)):
    if not content.strip():
        return PlainTextResponse("No content provided", status_code=400)

    job_id = str(uuid.uuid4())
    output_path = f"{OUTPUT_DIR}/{job_id}.pdf"

    styles = getSampleStyleSheet()
    normal = styles["Normal"]
    h1 = styles["Heading1"]
    h2 = styles["Heading2"]

    story = []
    soup = BeautifulSoup(content, "html.parser")

    for el in soup.children:
        if not hasattr(el, "name"):
            continue
        text = el.get_text().strip()
        if not text:
            continue

        if el.name == "h1":
            story.append(Paragraph(text, h1))
            story.append(Spacer(1, 12))
        elif el.name == "h2":
            story.append(Paragraph(text, h2))
            story.append(Spacer(1, 10))
        elif el.name == "p":
            story.append(Paragraph(el.decode_contents(), normal))
            story.append(Spacer(1, 8))
        elif el.name == "ul":
            items = [ListItem(Paragraph(li.get_text(), normal)) for li in el.find_all("li")]
            story.append(ListFlowable(items, bulletType="bullet"))
            story.append(Spacer(1, 8))

    pdf = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=1*inch,
        leftMargin=1*inch,
        topMargin=1*inch,
        bottomMargin=1*inch
    )
    pdf.build(story)

    cleanup_old_files()
    return FileResponse(output_path, filename="text.pdf")

# ---------------- CLEANUP ----------------

# ---------------- CLEANUP ----------------
def cleanup_old_files(max_age_minutes: int = 20):
    now = time.time()
    for folder in [UPLOAD_DIR, OUTPUT_DIR]:  # both folders are included here
        for file in os.listdir(folder):
            path = os.path.join(folder, file)
            if os.path.isfile(path) and now - os.path.getmtime(path) > max_age_minutes * 60:
                os.remove(path)

# ---------------- AUTOMATIC CLEANUP ON STARTUP ----------------

########################

@app.on_event("startup")
def startup_cleanup():
    cleanup_old_files(max_age_minutes=20)  # remove files older than 5 minutes



# ---------------- RUN ON LOCAL / RENDER ----------------
if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)


