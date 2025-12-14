from PIL import Image
from reportlab.pdfgen import canvas
from docx import Document

def image_to_pdf(image_path, output_pdf):
    image = Image.open(image_path)
    image.convert("RGB").save(output_pdf)

def text_to_pdf(text, output_pdf):
    c = canvas.Canvas(output_pdf)
    textobject = c.beginText(40, 800)
    for line in text.split("\n"):
        textobject.textLine(line)
    c.drawText(textobject)
    c.save()

def docx_to_pdf(docx_path, output_pdf):
    doc = Document(docx_path)
    c = canvas.Canvas(output_pdf)
    y = 800
    for para in doc.paragraphs:
        c.drawString(40, y, para.text)
        y -= 20
        if y < 40:
            c.showPage()
            y = 800
    c.save()
