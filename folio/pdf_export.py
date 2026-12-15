"""Paginated PDFs with embedded fonts and question blocks kept together."""
import io
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import reportlab


def make_pdf(lines):
    if 'FolioVera' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont('FolioVera',str(Path(reportlab.__file__).parent/'fonts'/'Vera.ttf')))
    stream=io.BytesIO()
    style=ParagraphStyle('Folio',fontName='FolioVera',fontSize=10,leading=13,spaceAfter=1)
    title=ParagraphStyle('FolioTitle',parent=style,fontSize=16,leading=22,spaceAfter=12)
    groups=[];block=[]
    for line in lines:
        if not str(line).strip():
            if block:groups.append(block);block=[]
        else:block.append(str(line))
    if block:groups.append(block)
    story=[]
    for index,group in enumerate(groups):
        content=[Paragraph(escape(line).replace('\n','<br/>'), title if index==0 and j==0 else style) for j,line in enumerate(group)]
        story.extend([KeepTogether(content),Spacer(1,10)])
    def footer(canvas,doc):
        canvas.setTitle('Folio assessment export')
        canvas.setFont('FolioVera',8)
        canvas.drawString(48,30,'Folio | Assessment workspace')
        canvas.drawRightString(564,30,str(doc.page))
    SimpleDocTemplate(stream,pagesize=(612,792),leftMargin=48,rightMargin=48,topMargin=48,bottomMargin=48).build(story,onFirstPage=footer,onLaterPages=footer)
    return stream.getvalue()
