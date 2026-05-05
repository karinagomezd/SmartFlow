import os
import time
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from config import CLASES, VIDEO_PATH


class ExportadorExcel:
    """Genera el reporte Excel con 3 hojas y gráficas embebidas."""

    def __init__(self, excel_path):
        self.path = excel_path

    def generar(self, conteo_por_clase, conteo_por_segundo, metricas, texto_analisis, rutas_graficas):
        wb = Workbook()

        self._hoja_resumen(wb, conteo_por_clase, metricas, rutas_graficas)
        self._hoja_serie_temporal(wb, conteo_por_segundo, metricas, rutas_graficas)
        self._hoja_metricas(wb, metricas, texto_analisis)

        wb.save(self.path)
        print(f"Excel guardado en: {self.path}")

    # ── hojas ─────────────────────────────────────────────────────────────────

    def _hoja_resumen(self, wb, conteo, metricas, rutas):
        ws = wb.active
        ws.title = "Resumen"
        ws.append(["Video",        os.path.basename(VIDEO_PATH)])
        ws.append(["Fecha",        time.strftime('%Y-%m-%d %H:%M:%S')])
        ws.append(["Duración (s)", int(metricas['duration_seconds'])])
        ws.append([])
        ws.append(["Clase", "Conteo", "Porcentaje", "Promedio/min"])
        for c in CLASES:
            ws.append([c, conteo[c],
                       f"{metricas['porcentajes'][c]:.2f}%",
                       f"{metricas['promedio_por_min'][c]:.2f}"])
        ws.append([])
        ws.append(["Total vehículos",  metricas['total']])
        ws.append(["Flujo (veh/min)",  f"{metricas['veh_por_min']:.2f}"])
        ws.append(["Nivel de tráfico", metricas.get('nivel_trafico', 'N/A')])

        try:
            img_bar       = XLImage(rutas["bar"]);  img_bar.width  = 420; img_bar.height  = 260
            img_pie       = XLImage(rutas["pie"]);  img_pie.width  = 300; img_pie.height  = 300
            ws.add_image(img_bar, "F2")
            ws.add_image(img_pie, "F20")
        except Exception as e:
            print("Advertencia Excel resumen:", e)

    def _hoja_serie_temporal(self, wb, conteo_por_segundo, metricas, rutas):
        ws = wb.create_sheet(title="Serie Temporal")
        ws.append(["Segundo"] + CLASES + ["Total_por_segundo"])
        for sec in metricas["secs_sorted"]:
            row = ([sec] +
                   [conteo_por_segundo[sec].get(c, 0) for c in CLASES] +
                   [sum(conteo_por_segundo[sec].values())])
            ws.append(row)

        try:
            img_time  = XLImage(rutas["time"]);  img_time.width  = 520; img_time.height  = 210
            img_stack = XLImage(rutas["stack"]); img_stack.width = 600; img_stack.height = 220
            ws.add_image(img_time,  "F2")
            ws.add_image(img_stack, "F16")
        except Exception as e:
            print("Advertencia Excel serie:", e)

    def _hoja_metricas(self, wb, metricas, texto_analisis):
        ws = wb.create_sheet(title="Métricas")
        ws.append(["Métrica", "Valor"])
        ws.append(["Total vehículos",          metricas['total']])
        ws.append(["Duración (s)",             metricas['duration_seconds']])
        ws.append(["Flujo promedio (veh/min)", f"{metricas['veh_por_min']:.2f}"])
        ws.append(["Nivel de tráfico",         metricas.get('nivel_trafico', 'N/A')])
        ws.append(["Pico segundo",             metricas['peak_sec'] or "N/A"])
        ws.append(["Pico cantidad (veh/seg)",  metricas['peak_count']])
        ws.append(["Coef. variación (%)",      f"{metricas['cv']:.2f}"])
        ws.append(["Patrón temporal",          metricas.get('patron', 'N/A')])
        ws.append(["Segundos con actividad",   metricas['segundos_activos']])
        ws.append(["Ratio camión/auto",        f"{metricas['ratio_truck_car']:.2f}"])
        ws.append(["Tipo de vía estimado",     metricas.get('tipo_via', 'N/A')])
        for c in CLASES:
            ws.append([f"Promedio/min {c}", f"{metricas['promedio_por_min'][c]:.2f}"])
        ws.append([])
        ws.append(["ANÁLISIS INTERPRETATIVO"])
        for line in texto_analisis.split("\n"):
            ws.append([line])
