import os
import matplotlib.pyplot as plt

# ─── RUTAS ───────────────────────────────────────────────────────────────────
VIDEO_PATH  = r"C:\Users\Public\Videos\video1.mp4"
MODEL_PATH  = "yolov8n.pt"
TRACKER_CFG = "bytetrack.yaml"

DOWNLOADS  = os.path.join(os.path.expanduser("~"), "Downloads")
if not os.path.isdir(DOWNLOADS):
    os.makedirs(DOWNLOADS)

CSV_PATH   = os.path.join(DOWNLOADS, "conteo_avanzado.csv")
PDF_PATH   = os.path.join(DOWNLOADS, "reporte_conteo_avanzado.pdf")
EXCEL_PATH = os.path.join(DOWNLOADS, "conteo_avanzado.xlsx")
BAR_PATH   = os.path.join(DOWNLOADS, "grafica_barras.png")
HBAR_PATH  = os.path.join(DOWNLOADS, "grafica_barras_horiz.png")
PIE_PATH   = os.path.join(DOWNLOADS, "grafica_pastel.png")
TIME_PATH  = os.path.join(DOWNLOADS, "grafica_tiempo.png")
STACK_PATH = os.path.join(DOWNLOADS, "grafica_stacked.png")

# ─── CLASES ──────────────────────────────────────────────────────────────────
CLASES    = ["car", "motorcycle", "truck"]
CLASE_IDS = {2: "car", 3: "motorcycle", 7: "truck"}
VERBOSE   = True

# ─── DISEÑO ──────────────────────────────────────────────────────────────────
COLORES = ["#3B82F6", "#F59E0B", "#10B981"]

plt.rcParams.update({
    "figure.facecolor":  "#F8FAFC",
    "axes.facecolor":    "#F1F5F9",
    "axes.edgecolor":    "#CBD5E1",
    "axes.titlesize":    14,
    "axes.titleweight":  "bold",
    "axes.labelsize":    11,
    "axes.grid":         True,
    "grid.color":        "#E2E8F0",
    "grid.linestyle":    "--",
    "font.family":       "DejaVu Sans",
    "text.color":        "#1E293B",
})
