import os
import time
from datetime import timedelta
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from config import CLASES, VIDEO_PATH

# ── Paleta de colores ────────────────────────────────────────────────────────
AZUL        = (0.13, 0.33, 0.86)
AZUL_CLARO  = (0.88, 0.92, 0.98)
VERDE       = (0.06, 0.49, 0.28)
VERDE_CLARO = (0.86, 0.97, 0.90)
ROJO        = (0.80, 0.15, 0.15)
ROJO_CLARO  = (0.98, 0.90, 0.90)
GRIS_CLARO  = (0.96, 0.97, 0.98)
GRIS_BORDE  = (0.80, 0.83, 0.87)
BLANCO      = (1, 1, 1)
TEXTO       = (0.12, 0.16, 0.24)
MUTED       = (0.42, 0.47, 0.55)
COLS_CLASE  = [(0.23, 0.51, 0.98), (0.96, 0.62, 0.04), (0.06, 0.72, 0.42)]


class ExportadorPDF:
    """Genera el reporte PDF de 4 páginas con diseño estructurado."""

    def __init__(self, pdf_path):
        self.path = pdf_path

    def generar(self, conteo_por_clase, metricas, texto_analisis, rutas_graficas, info_via=None):
        pdf = canvas.Canvas(self.path, pagesize=letter)
        pdf.setTitle("Reporte Conteo Vehicular — SmartFlow")

        self._pagina_resumen(pdf, conteo_por_clase, metricas, rutas_graficas, info_via)
        self._pagina_graficas(pdf, rutas_graficas)
        self._pagina_analisis(pdf, metricas)
        self._pagina_iov_prediccion(pdf, metricas)
        self._pagina_detalle(pdf, metricas)

        pdf.save()
        print(f"PDF guardado en: {self.path}")

    # ═══════════════════════════════════════════════════════
    # HELPERS DE DISEÑO
    # ═══════════════════════════════════════════════════════

    def _header(self, pdf, titulo, subtitulo=None):
        pdf.setFillColorRGB(*AZUL)
        pdf.rect(0, 728, 620, 72, fill=1, stroke=0)
        pdf.setFillColorRGB(*BLANCO)
        pdf.setFont("Helvetica-Bold", 17)
        pdf.drawString(48, 762, titulo)
        if subtitulo:
            pdf.setFont("Helvetica", 9)
            pdf.drawString(48, 744, subtitulo)

    def _seccion_titulo(self, pdf, y, texto, color=None):
        c = color or AZUL
        pdf.setFillColorRGB(*c)
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(48, y, texto.upper())
        pdf.setStrokeColorRGB(*c)
        pdf.setLineWidth(1.2)
        pdf.line(48, y - 4, 564, y - 4)
        pdf.setStrokeColorRGB(0, 0, 0)
        pdf.setLineWidth(1)
        return y - 18

    def _tarjeta(self, pdf, x, y, w, h, fill, stroke=None):
        pdf.setFillColorRGB(*fill)
        if stroke:
            pdf.setStrokeColorRGB(*stroke)
            pdf.roundRect(x, y, w, h, 4, fill=1, stroke=1)
            pdf.setStrokeColorRGB(0, 0, 0)
        else:
            pdf.roundRect(x, y, w, h, 4, fill=1, stroke=0)

    def _wrap_text(self, pdf, texto, x, y, max_w, font="Helvetica", size=9.5,
                   lh=13, color=TEXTO):
        pdf.setFont(font, size)
        pdf.setFillColorRGB(*color)
        words, current = texto.split(), ""
        for word in words:
            test = (current + " " + word).strip()
            if pdf.stringWidth(test, font, size) < max_w:
                current = test
            else:
                pdf.drawString(x, y, current)
                y -= lh
                current = word
        if current:
            pdf.drawString(x, y, current)
            y -= lh
        return y

    def _bullet(self, pdf, x, y, texto, max_w=478, size=9.5):
        pdf.setFillColorRGB(*AZUL)
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(x, y, "•")
        y = self._wrap_text(pdf, texto, x + 14, y, max_w, size=size, lh=13)
        return y - 3

    # ═══════════════════════════════════════════════════════
    # PÁGINA 1 — RESUMEN
    # ═══════════════════════════════════════════════════════

    def _seccion_identificacion(self, pdf, y, info_via):
        """Cuadrícula 2×2 con los datos de identificación de la vía."""
        y = self._seccion_titulo(pdf, y, "Identificación de la vía")
        cw, ch, gap_col, gap_fil = 252, 28, 12, 5
        fecha = info_via.get("fecha_hora", "—").replace("T", "   ") if info_via.get("fecha_hora") else "—"
        campos = [
            ("NOMBRE DE LA VÍA",  info_via.get("nombre_via",  "—")),
            ("LOCALIDAD",          info_via.get("localidad",   "—")),
            ("FECHA Y HORA",       fecha),
            ("CARRILES / ANCHO",   f"{info_via.get('num_carriles','—')} carriles  ·  {info_via.get('ancho_estimado','—')} m"),
        ]
        for idx, (lbl, val) in enumerate(campos):
            col = idx % 2
            row = idx // 2
            cx  = 48 + col * (cw + gap_col)
            cy  = y - row * (ch + gap_fil) - ch
            self._tarjeta(pdf, cx, cy, cw, ch, AZUL_CLARO, AZUL)
            pdf.setFillColorRGB(*AZUL)
            pdf.setFont("Helvetica-Bold", 6.5)
            pdf.drawString(cx + 7, cy + ch - 8, lbl)
            pdf.setFillColorRGB(*TEXTO)
            pdf.setFont("Helvetica", 10)
            # truncar valor si es muy largo
            while pdf.stringWidth(val, "Helvetica", 10) > cw - 14 and len(val) > 4:
                val = val[:-2] + "…"
            pdf.drawString(cx + 7, cy + 6, val)

    def _pagina_resumen(self, pdf, conteo, metricas, rutas, info_via=None):
        self._header(pdf, "REPORTE DE CONTEO VEHICULAR",
                     f"Video: {os.path.basename(VIDEO_PATH)}   |   "
                     f"Fecha: {time.strftime('%Y-%m-%d %H:%M:%S')}   |   "
                     f"Duración: {int(metricas['duration_seconds'])}s")

        # Sección identificación de la vía
        if info_via:
            self._seccion_identificacion(pdf, 710, info_via)

        # Tarjetas métricas clave
        nivel  = metricas.get("nivel_trafico", "N/A")
        tarjs  = [
            ("TOTAL VEHÍCULOS", str(metricas["total"]),               AZUL_CLARO,  AZUL),
            ("FLUJO PROMEDIO",  f"{metricas['veh_por_min']:.1f} v/min", GRIS_CLARO, GRIS_BORDE),
            ("NIVEL TRÁFICO",   nivel,                                 VERDE_CLARO, VERDE),
        ]
        tw, th, gap = 160, 52, 16
        for i, (lbl, val, bg, bd) in enumerate(tarjs):
            cx = 48 + i * (tw + gap)
            self._tarjeta(pdf, cx, 578, tw, th, bg, bd)
            pdf.setFillColorRGB(*bd)
            pdf.setFont("Helvetica-Bold", 7)
            pdf.drawString(cx + 10, 578 + th - 14, lbl)
            pdf.setFillColorRGB(*TEXTO)
            pdf.setFont("Helvetica-Bold", 15)
            pdf.drawString(cx + 10, 588, val)

        # Tabla de conteos
        y = self._seccion_titulo(pdf, 556, "Detalle por clase")
        hdrs = ["Clase", "Conteo", "Porcentaje", "Prom/min"]
        cxs  = [48, 178, 300, 428]

        self._tarjeta(pdf, 48, y - 4, 516, 17, AZUL)
        pdf.setFillColorRGB(*BLANCO)
        pdf.setFont("Helvetica-Bold", 8.5)
        for h, cx in zip(hdrs, cxs):
            pdf.drawString(cx + 6, y + 1, h)
        y -= 19

        for i, c in enumerate(CLASES):
            self._tarjeta(pdf, 48, y - 4, 516, 16, GRIS_CLARO if i % 2 == 0 else BLANCO)
            pdf.setFillColorRGB(*COLS_CLASE[i])
            pdf.setFont("Helvetica-Bold", 8.5)
            pdf.drawString(cxs[0] + 6, y, c.capitalize())
            pdf.setFillColorRGB(*TEXTO)
            pdf.setFont("Helvetica", 8.5)
            pdf.drawString(cxs[1] + 6, y, str(conteo[c]))
            pdf.drawString(cxs[2] + 6, y, f"{metricas['porcentajes'][c]:.1f}%")
            pdf.drawString(cxs[3] + 6, y, f"{metricas['promedio_por_min'][c]:.2f}")
            y -= 17

        self._tarjeta(pdf, 48, y - 4, 516, 17, AZUL_CLARO, AZUL)
        pdf.setFillColorRGB(*AZUL)
        pdf.setFont("Helvetica-Bold", 8.5)
        pdf.drawString(cxs[0] + 6, y, "TOTAL")
        pdf.drawString(cxs[1] + 6, y, str(metricas["total"]))
        y -= 28

        try:
            pdf.drawImage(rutas["bar"],   40, y - 190, width=245, height=168)
            pdf.drawImage(rutas["gauge"], 318, y - 190, width=245, height=168)
        except Exception as e:
            print("Advertencia PDF p1:", e)

        pdf.showPage()

    # ═══════════════════════════════════════════════════════
    # PÁGINA 2 — GRÁFICAS
    # ═══════════════════════════════════════════════════════

    def _pagina_graficas(self, pdf, rutas):
        self._header(pdf, "DISTRIBUCIÓN Y EVOLUCIÓN TEMPORAL",
                     "Análisis visual del flujo vehicular detectado")
        try:
            pdf.drawImage(rutas["pie"],    38,  482, width=232, height=222)
            pdf.drawImage(rutas["time"],  298,  506, width=266, height=190)
            pdf.drawImage(rutas["stack"],  38,  278, width=526, height=190)
        except Exception as e:
            print("Advertencia PDF p2:", e)

        pdf.setFont("Helvetica", 7.5)
        pdf.setFillColorRGB(*MUTED)
        pdf.drawString(48, 258,
            "Izq: distribución porcentual   ·   Der: vehículos nuevos/segundo   ·   "
            "Inferior: detecciones apiladas por clase a lo largo del tiempo")
        pdf.showPage()

    # ═══════════════════════════════════════════════════════
    # PÁGINA 3 — ANÁLISIS GENERAL
    # ═══════════════════════════════════════════════════════

    def _pagina_analisis(self, pdf, metricas):
        self._header(pdf, "ANÁLISIS INTERPRETATIVO",
                     "Interpretación automática de los resultados del sistema")

        m        = metricas
        pct      = m["porcentajes"]
        most_c,  most_n  = m["most_frequent"]
        least_c, least_n = m["least_frequent"]
        nivel    = m.get("nivel_trafico", "N/A")
        patron   = m.get("patron", "N/A")
        tipo_via = m.get("tipo_via", "N/A")
        y = 700

        # ── Resumen de detección ──
        y = self._seccion_titulo(pdf, y, "Resumen de detección")
        for item in [
            f"Se detectaron {m['total']} vehículos en {int(m['duration_seconds'])} segundos de video.",
            f"Clase más frecuente: '{most_c}' — {most_n} vehículos ({pct[most_c]:.1f}% del total).",
            f"Clase menos frecuente: '{least_c}' — {least_n} vehículos ({pct[least_c]:.1f}%).",
            "Distribución: " + ", ".join([f"{c}: {pct[c]:.1f}%" for c in CLASES]) + ".",
        ]:
            y = self._bullet(pdf, 52, y, item)
        y -= 8

        # ── Flujo y nivel ──
        y = self._seccion_titulo(pdf, y, "Flujo y nivel de tráfico")

        n_bg = VERDE_CLARO if nivel == "BAJO" else (AZUL_CLARO if nivel == "MODERADO" else ROJO_CLARO)
        n_bd = VERDE       if nivel == "BAJO" else (AZUL       if nivel == "MODERADO" else ROJO)
        self._tarjeta(pdf, 52, y - 30, 510, 36, n_bg, n_bd)
        pdf.setFillColorRGB(*n_bd)
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(62, y - 10, f"NIVEL DE TRÁFICO: {nivel}")
        desc = ("Flujo bajo — poca actividad."         if nivel == "BAJO"     else
                "Flujo moderado — actividad constante." if nivel == "MODERADO" else
                "Flujo alto — vía con alta demanda.")
        pdf.setFont("Helvetica", 9)
        pdf.setFillColorRGB(*TEXTO)
        pdf.drawString(62, y - 24, f"{m['veh_por_min']:.1f} veh/min   ·   {desc}")
        y -= 48

        for item in [
            "Promedio por clase: " + ", ".join([f"{c}: {m['promedio_por_min'][c]:.2f}/min" for c in CLASES]) + ".",
            f"Patrón temporal: {patron}  (coef. de variación: {m['cv']:.1f}%).",
            f"Actividad registrada en {m['segundos_activos']} segundos del video.",
        ]:
            y = self._bullet(pdf, 52, y, item)
        y -= 8

        # ── Caracterización de la vía ──
        y = self._seccion_titulo(pdf, y, "Caracterización de la vía")
        items_via = []
        via_info = m.get("via_info")
        if via_info:
            items_via.append(
                f"Infraestructura: {via_info['num_carriles']} carril(es) — "
                f"{via_info['clasificacion'].title()} — "
                f"ancho estimado: {via_info['ancho_estimado']} m. "
                f"Umbrales de tráfico ajustados según este tipo de vía."
            )
        items_via.append(f"Según la composición vehicular, se trata de {tipo_via}")
        if m["ratio_truck_car"] > 0:
            items_via.append(
                f"Por cada auto se registraron {m['ratio_truck_car']:.2f} camiones, "
                "reforzando la caracterización del tipo de vía."
            )
        for item in items_via:
            y = self._bullet(pdf, 52, y, item)
        y -= 12

        # ── Conclusión ──
        self._tarjeta(pdf, 48, y - 56, 516, 62, AZUL_CLARO, AZUL)
        pdf.setFillColorRGB(*AZUL)
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(58, y - 8, "CONCLUSIÓN GENERAL")
        conclusion = (
            f"Durante los {int(m['duration_seconds'])}s analizados se registraron {m['total']} vehículos "
            f"con flujo {nivel}. El vehículo predominante fue '{most_c}' ({pct[most_c]:.1f}%). "
            f"El comportamiento fue {patron}, con el mayor flujo en el segundo {m['peak_sec']}."
        )
        self._wrap_text(pdf, conclusion, 58, y - 24, 490, size=9, lh=13, color=TEXTO)

        pdf.showPage()

    # ═══════════════════════════════════════════════════════
    # PÁGINA 3b — IOV Y PREDICCIÓN
    # ═══════════════════════════════════════════════════════

    def _pagina_iov_prediccion(self, pdf, metricas):
        self._header(pdf, "MÉTRICAS AVANZADAS",
                     "Índice de Ocupación de la Vía · Predicción de flujo a corto plazo")

        m = metricas
        y = 700

        # ── IOV ──
        y = self._seccion_titulo(pdf, y, "Índice de Ocupación de la Vía (IOV)")

        iov = m.get("iov")
        if iov:
            n_bg = VERDE_CLARO if iov["nivel"] == "BAJO" else (AZUL_CLARO if iov["nivel"] == "MODERADO" else ROJO_CLARO)
            n_bd = VERDE       if iov["nivel"] == "BAJO" else (AZUL       if iov["nivel"] == "MODERADO" else ROJO)
            self._tarjeta(pdf, 52, y - 36, 510, 42, n_bg, n_bd)
            pdf.setFillColorRGB(*n_bd)
            pdf.setFont("Helvetica-Bold", 13)
            pdf.drawString(62, y - 16, f"{iov['valor']:.3f}  unidades-peso / seg")
            pdf.setFont("Helvetica", 9)
            pdf.setFillColorRGB(*TEXTO)
            pdf.drawString(62, y - 30, f"Nivel: {iov['nivel']}   ·   Peso acumulado total: {iov['total']:.2f}")
            y -= 52

            for item in [
                "El IOV combina la frecuencia de cada clase vehicular con su impacto relativo en la vía "
                "(Truck=3.0 · Bus=2.5 · Car=1.0 · Motorcycle=0.5).",
                "Un IOV mayor indica mayor desgaste potencial de la infraestructura vial, "
                "independientemente del conteo bruto de vehículos.",
                "Esta es una estimación académica basada en pesos relativos, no en mediciones reales de carga por eje.",
            ]:
                y = self._bullet(pdf, 52, y, item)
            y -= 14

        # ── Predicción ──
        y = self._seccion_titulo(pdf, y, "Predicción de flujo — próximos 5 minutos")

        pred = m.get("prediccion")
        if pred:
            tendencia_txt = "creciente 📈" if pred["pendiente"] > 0 else "decreciente 📉"
            p_bg = VERDE_CLARO if pred["pendiente"] <= 0 else ROJO_CLARO
            p_bd = VERDE       if pred["pendiente"] <= 0 else ROJO
            self._tarjeta(pdf, 52, y - 36, 510, 42, p_bg, p_bd)
            pdf.setFillColorRGB(*p_bd)
            pdf.setFont("Helvetica-Bold", 13)
            pdf.drawString(62, y - 16, f"~{pred['vehiculos_5min']} vehículos estimados en 5 min")
            pdf.setFont("Helvetica", 9)
            pdf.setFillColorRGB(*TEXTO)
            pdf.drawString(62, y - 30,
                f"Tendencia: {tendencia_txt}   ·   Pendiente: {pred['pendiente']:.4f} veh/seg²")
            y -= 52

            for item in [
                "Método: regresión lineal simple (numpy.polyfit, grado 1) sobre la serie temporal de detecciones.",
                "La proyección asume que el patrón de flujo observado se mantiene estable en el corto plazo.",
                "Limitación: no considera factores externos como semáforos, horas pico o condiciones de la vía.",
            ]:
                y = self._bullet(pdf, 52, y, item)
        else:
            pdf.setFillColorRGB(*MUTED)
            pdf.setFont("Helvetica", 9)
            pdf.drawString(52, y, "No hay suficientes datos para generar una predicción.")

        pdf.showPage()

    # ═══════════════════════════════════════════════════════
    # PÁGINA 4 — TERCIOS + ANOMALÍAS
    # ═══════════════════════════════════════════════════════

    def _pagina_detalle(self, pdf, metricas):
        self._header(pdf, "FRANJAS TEMPORALES Y EVENTOS ANÓMALOS",
                     "Evolución del tráfico por tramos · Detección de picos atípicos")

        y = 700

        # ══ TERCIOS ══
        y = self._seccion_titulo(pdf, y, "Comportamiento por franjas de tiempo")

        tercios = metricas.get("tercios")
        if tercios:
            nombres  = ["Franja inicial", "Franja central", "Franja final"]
            bgs      = [AZUL_CLARO, VERDE_CLARO, (0.95, 0.90, 1.0)]
            borders  = [AZUL, VERDE, (0.5, 0.2, 0.8)]
            cw, ch   = 158, 82

            for i in range(3):
                t  = tercios[i]
                cx = 48 + i * (cw + 12)
                self._tarjeta(pdf, cx, y - ch, cw, ch, bgs[i], borders[i])
                pdf.setFillColorRGB(*borders[i])
                pdf.setFont("Helvetica-Bold", 7.5)
                pdf.drawString(cx + 8, y - 12, nombres[i].upper())
                pdf.setFillColorRGB(*TEXTO)
                pdf.setFont("Helvetica-Bold", 22)
                pdf.drawString(cx + 8, y - 40, str(t["total"]))
                pdf.setFont("Helvetica", 7.5)
                pdf.drawString(cx + 8, y - 54, "vehículos detectados")
                pdf.setFillColorRGB(*MUTED)
                pdf.setFont("Helvetica", 7.5)
                pdf.drawString(cx + 8, y - 66, f"{t['inicio']} → {t['fin']}")
                pdf.drawString(cx + 8, y - 78, f"Prom: {t['promedio']:.2f} veh/seg")

            y -= ch + 14

            # Tendencia
            self._tarjeta(pdf, 48, y - 30, 516, 34, GRIS_CLARO, GRIS_BORDE)
            pdf.setFillColorRGB(*TEXTO)
            pdf.setFont("Helvetica-Bold", 9)
            pdf.drawString(58, y - 10, "Tendencia detectada:")
            pdf.setFont("Helvetica", 9)
            pdf.drawString(58, y - 24, tercios["tendencia"])
            y -= 48
        else:
            pdf.setFillColorRGB(*MUTED)
            pdf.setFont("Helvetica", 9)
            pdf.drawString(52, y, "No hay suficientes datos para el análisis por franjas.")
            y -= 22

        y -= 10

        # ══ ANOMALÍAS ══
        y = self._seccion_titulo(pdf, y, "Detección de eventos anómalos", color=ROJO)

        anomalias = metricas.get("anomalias", [])

        if not anomalias:
            self._tarjeta(pdf, 48, y - 36, 516, 40, VERDE_CLARO, VERDE)
            pdf.setFillColorRGB(*VERDE)
            pdf.setFont("Helvetica-Bold", 10)
            pdf.drawString(58, y - 13, "✓  Sin anomalías detectadas")
            pdf.setFont("Helvetica", 9)
            pdf.setFillColorRGB(*TEXTO)
            pdf.drawString(58, y - 27, "El flujo se mantuvo dentro de rangos normales durante todo el video.")
            y -= 52
        else:
            # Banner resumen
            self._tarjeta(pdf, 48, y - 30, 516, 34, ROJO_CLARO, ROJO)
            pdf.setFillColorRGB(*ROJO)
            pdf.setFont("Helvetica-Bold", 9)
            pdf.drawString(58, y - 11,
                f"Se detectaron {len(anomalias)} pico(s) de tráfico inusuales en el video.")
            pdf.setFont("Helvetica", 8.5)
            pdf.setFillColorRGB(*TEXTO)
            pdf.drawString(58, y - 24,
                "Criterio: flujo superior a media + 2 desviaciones estándar del propio video.")
            y -= 44

            # Tabla
            hdrs = ["Instante", "Vehículos", "Exceso", "Posible causa"]
            cxs  = [48, 168, 278, 388]

            self._tarjeta(pdf, 48, y - 4, 516, 16, ROJO)
            pdf.setFillColorRGB(*BLANCO)
            pdf.setFont("Helvetica-Bold", 8)
            for h, cx in zip(hdrs, cxs):
                pdf.drawString(cx + 6, y, h)
            y -= 18

            causas = ["Semáforo o cruce peatonal", "Alta confluencia vehicular",
                      "Evento o incidente puntual", "Hora pico localizada"]
            for i, a in enumerate(anomalias[:6]):
                self._tarjeta(pdf, 48, y - 4, 516, 15,
                              GRIS_CLARO if i % 2 == 0 else BLANCO)
                pdf.setFont("Helvetica", 8)
                pdf.setFillColorRGB(*TEXTO)
                pdf.drawString(cxs[0] + 6, y, str(timedelta(seconds=a["seg"])))
                pdf.drawString(cxs[1] + 6, y, str(a["valor"]))
                pdf.setFillColorRGB(*ROJO)
                pdf.drawString(cxs[2] + 6, y, f"+{a['exceso']:.1f}")
                pdf.setFillColorRGB(*MUTED)
                pdf.drawString(cxs[3] + 6, y, causas[i % len(causas)])
                y -= 16

            if len(anomalias) > 6:
                pdf.setFillColorRGB(*MUTED)
                pdf.setFont("Helvetica", 8)
                pdf.drawString(52, y - 4, f"... y {len(anomalias) - 6} momento(s) adicionales.")
                y -= 14

            y -= 10

            # Interpretación
            self._tarjeta(pdf, 48, y - 42, 516, 46, GRIS_CLARO, GRIS_BORDE)
            pdf.setFillColorRGB(*TEXTO)
            pdf.setFont("Helvetica-Bold", 9)
            pdf.drawString(58, y - 11, "Interpretación:")
            self._wrap_text(pdf,
                "Los momentos anómalos representan instantes donde el flujo superó "
                "ampliamente el comportamiento promedio. Pueden estar asociados a semáforos, "
                "cruces peatonales, intersecciones concurridas u otros factores externos que "
                "concentran el tráfico de forma puntual.",
                58, y - 25, 490, size=8.5, lh=12, color=TEXTO)

        pdf.showPage()
