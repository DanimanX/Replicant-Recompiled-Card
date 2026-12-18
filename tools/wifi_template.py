"""Print U11 lands from the routed board. Requires KiCad Python and reportlab."""
from pathlib import Path
import pcbnew
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

root = Path(__file__).resolve().parents[1]
board = pcbnew.LoadBoard(str(root / "hardware/rr_card/rr_card.kicad_pcb"))
module = board.FindFootprintByReference("U11")
pdf = Canvas(str(root / "docs/U11.pdf"), pagesize=A4, invariant=True)
pdf.setTitle("RR Card | U11 | BL-R8188EU1")
pdf.scale(mm, mm)
pdf.setFont("Helvetica-Bold", 6)
pdf.drawString(24, 266, "RR Card   /   U11   /   BL-R8188EU1")
pdf.setFont("Helvetica", 3.6)
for y, line in [(254, "Vista posterior con USB-C arriba. Imprimir en A4 al 100 %, sin ajustar."),
                (246, "Verificar la escala y superponer el módulo con los contactos hacia el papel."),
                (238, "Confirmar la posición de ANT y GND con la muestra antes de fabricar.")]:
    pdf.drawString(24, y, line)
pdf.setLineWidth(0.15)
pdf.rect(25, 202, 20, 20)
pdf.drawString(51, 211, "Control de escala   20 x 20 mm")
for cy, scale in [(176, 1), (99, 6)]:
    pdf.drawString(24, cy, f"{scale}:1")
    pdf.saveState()
    pdf.translate(105, cy)
    pdf.scale(scale, scale)
    pdf.setLineWidth(0.12 / scale)
    for pad in module.Pads():
        x, y = pcbnew.ToMM(module.GetPosition() - pad.GetPosition())
        box = pad.GetBoundingBox()
        w, h = pcbnew.ToMM(box.GetSize())
        pdf.setFillGray(0.82)
        pdf.rect(x-w/2, y-h/2, w, h, fill=1)
        if scale > 1:
            pdf.setFillGray(0)
            pdf.setFont("Helvetica-Bold", 0.44)
            pdf.drawCentredString(x, y-0.15, pad.GetNumber())
    pdf.rect(-6.5, -6.15, 13, 12.3)
    pdf.restoreState()
pdf.setFont("Helvetica", 3.7)
pdf.drawCentredString(105, 151, "6  ANT      5  GND")
pdf.drawCentredString(105, 43, "1  3V3       2  D-       3  D+       4  GND")
pdf.save()
