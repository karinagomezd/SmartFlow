import numpy as np
from datetime import timedelta
from config import CLASES


class Analizador:
    """Calcula métricas e interpreta los resultados de la detección."""

    def __init__(self, conteo_por_clase, conteo_por_segundo, duration_seconds, num_carriles=1):
        self.conteo          = conteo_por_clase
        self.por_segundo     = conteo_por_segundo
        self.duration        = duration_seconds
        self.num_carriles    = max(1, int(num_carriles))
        self.metricas        = {}
        self.texto_analisis  = ""

        # Se calculan al construir
        self._calcular_metricas()
        self._generar_analisis()

    # ── Métricas ──────────────────────────────────────────────────────────────

    def _calcular_metricas(self):
        total = sum(self.conteo.values())
        secs  = sorted(self.por_segundo.keys())
        time_y = [sum(self.por_segundo[s].values()) for s in secs]

        if total > 0:
            porcentajes      = {c: (self.conteo[c] / total) * 100 for c in CLASES}
            duration_min     = max(self.duration / 60, 1/60)
            promedio_por_min = {c: self.conteo[c] / duration_min for c in CLASES}
            veh_por_min      = total / duration_min

            if secs:
                sec_totals = {s: sum(self.por_segundo[s].values()) for s in secs}
                peak_sec   = max(sec_totals, key=sec_totals.get)
                peak_count = sec_totals[peak_sec]
            else:
                peak_sec = peak_count = None

            cv = 0
            if len(time_y) > 1:
                media = np.mean(time_y)
                cv    = (np.std(time_y) / media * 100) if media > 0 else 0

            ratio_truck_car = (self.conteo["truck"] / self.conteo["car"]
                               if self.conteo["car"] > 0 else 0)
            segundos_activos = sum(1 for s in secs if sum(self.por_segundo[s].values()) > 0)

            # ── PUNTO 1: Análisis por tercios ─────────────────────────────────
            tercios = self._analizar_tercios(secs, time_y)

            # ── PUNTO 3: Detección de anomalías ───────────────────────────────
            anomalias = self._detectar_anomalias(secs, time_y)

            # ── PUNTO 4: Índice de Ocupación de la Vía (IOV) ─────────────────
            iov = self._calcular_iov(self.conteo, self.duration, self.num_carriles)

            # ── PUNTO 5: Predicción de flujo a corto plazo ────────────────────
            prediccion = self._predecir_flujo(secs, time_y)

        else:
            porcentajes = promedio_por_min = {c: 0 for c in CLASES}
            veh_por_min = peak_sec = peak_count = ratio_truck_car = cv = 0
            segundos_activos = 0
            tercios   = None
            anomalias = []
            iov       = None
            prediccion = None

        via_info = self._calcular_via_info(self.num_carriles)

        self.metricas = {
            "total":              total,
            "porcentajes":        porcentajes,
            "promedio_por_min":   promedio_por_min,
            "veh_por_min":        veh_por_min,
            "most_frequent":      max(self.conteo.items(), key=lambda x: x[1]) if total > 0 else (None, 0),
            "least_frequent":     min(self.conteo.items(), key=lambda x: x[1]) if total > 0 else (None, 0),
            "peak_sec":           peak_sec,
            "peak_count":         peak_count,
            "cv":                 cv,
            "ratio_truck_car":    ratio_truck_car,
            "segundos_activos":   segundos_activos,
            "duration_seconds":   self.duration,
            "secs_sorted":        secs,
            "time_y":             time_y,
            "tercios":            tercios,
            "anomalias":          anomalias,
            "iov":                iov,
            "prediccion":         prediccion,
            "via_info":           via_info,
        }

    # ── Análisis interpretativo ───────────────────────────────────────────────

    def _generar_analisis(self):
        m   = self.metricas
        pct = m["porcentajes"]
        lines = []

        if m["total"] == 0:
            lines.append("No se detectaron vehículos durante la ejecución.")
            self.texto_analisis = "\n".join(lines)
            return

        most_c,  most_n  = m["most_frequent"]
        least_c, least_n = m["least_frequent"]

        # 1. Resumen
        lines.append(
            f"Se detectaron {m['total']} vehículos en total durante "
            f"aproximadamente {int(m['duration_seconds'])} segundos de video."
        )

        # 1b. Contexto de la vía
        via_info = m.get("via_info")
        if via_info:
            lines.append(
                f"Contexto de la vía: {via_info['num_carriles']} carril(es), "
                f"clasificada como {via_info['clasificacion']} "
                f"(ancho estimado: {via_info['ancho_estimado']} m). "
                f"Los umbrales de nivel de tráfico se ajustan según este tipo de vía."
            )
        # 2. Frecuencias
        lines.append(
            f"La clase más frecuente fue '{most_c}' con {most_n} vehículos "
            f"({pct[most_c]:.1f}%), mientras que la menos frecuente fue "
            f"'{least_c}' con {least_n} vehículos ({pct[least_c]:.1f}%)."
        )
        # 3. Distribución
        lines.append(
            "Distribución por clase: " +
            ", ".join([f"{c}: {self.conteo[c]} ({pct[c]:.1f}%)" for c in CLASES]) + "."
        )
        # 4. Promedio por minuto
        lines.append(
            "Promedio de detección por minuto: " +
            ", ".join([f"{c}: {m['promedio_por_min'][c]:.2f}" for c in CLASES]) + "."
        )
        # 5. Nivel de tráfico
        nivel, interpretacion = self._nivel_trafico(m["total"], self.num_carriles)
        self.metricas["nivel_trafico"] = nivel
        lines.append(f"Nivel de tráfico: {nivel} ({m['total']} vehículos detectados en {self.num_carriles} carril(es)). {interpretacion}")

        # 6. Pico
        if m["peak_sec"] is not None:
            pct_pico = (m["peak_count"] / m["total"]) * 100
            ts = str(timedelta(seconds=m["peak_sec"]))
            lines.append(
                f"El momento de mayor congestión ocurrió a los {ts} del video, "
                f"concentrando el {pct_pico:.1f}% del tráfico total "
                f"({m['peak_count']} vehículos en un solo segundo). "
                f"Esto sugiere un evento puntual de alta afluencia."
            )
        else:
            lines.append("No se pudo calcular el pico de tráfico.")

        # 7. Tipo de vía
        tipo_via = self._tipo_via(pct)
        self.metricas["tipo_via"] = tipo_via
        lines.append(f"Según la composición vehicular, se trata de {tipo_via}")

        # 8. Patrón temporal
        patron, patron_det = self._patron_temporal(m["cv"])
        self.metricas["patron"] = patron
        lines.append(
            f"El patrón de flujo temporal fue {patron} "
            f"(coeficiente de variación: {m['cv']:.1f}%). {patron_det}"
        )
        # 9. Ratio camión/auto
        if m["ratio_truck_car"] > 0:
            lines.append(
                f"Por cada auto detectado se registraron {m['ratio_truck_car']:.2f} camiones, "
                f"lo que refuerza la caracterización del tipo de vía."
            )
        # 10. Actividad
        lines.append(
            f"El sistema registró actividad vehicular en {m['segundos_activos']} segundos distintos."
        )

        # 11. Análisis por tercios (PUNTO 1)
        if m["tercios"]:
            t = m["tercios"]
            lines.append(
                f"Al dividir el video en tres franjas de tiempo iguales: "
                f"en el primer tercio se detectaron {t[0]['total']} vehículos, "
                f"en el segundo {t[1]['total']} y en el tercero {t[2]['total']}. "
                f"{t['tendencia']}"
            )

        # 12. Anomalías (PUNTO 3)
        if m["anomalias"]:
            n_anomalias = len(m["anomalias"])
            segundos_anomalos = ", ".join([str(timedelta(seconds=a["seg"])) for a in m["anomalias"][:3]])
            lines.append(
                f"Se detectaron {n_anomalias} pico(s) de tráfico inusuales dentro del video "
                f"(flujo superior a la media + 2 desviaciones estándar del propio video) "
                f"en los instantes: {segundos_anomalos}{'...' if n_anomalias > 3 else ''}. "
                f"Estos picos podrían indicar semáforos, cruces peatonales u otros eventos puntuales."
            )
        else:
            lines.append(
                "No se detectaron anomalías en el flujo: el tráfico se mantuvo dentro de rangos normales."
            )

        # 13. Índice de Ocupación de la Vía (PUNTO 4)
        if m.get("iov") is not None:
            iov = m["iov"]
            lines.append(
                f"Índice de Ocupación de la Vía (IOV estimado): {iov['valor']:.2f} unidades-peso/seg. "
                f"Este índice combina el peso de cada clase vehicular (truck=3, bus=2.5, car=1, "
                f"motorcycle=0.5) y refleja el impacto real sobre la vía. "
                f"Nivel de ocupación: {iov['nivel']}."
            )

        # 14. Predicción a corto plazo (PUNTO 5)
        if m.get("prediccion") is not None:
            pred = m["prediccion"]
            lines.append(
                f"Predicción de flujo: basándose en la tendencia de los últimos segundos, "
                f"se estiman aproximadamente {pred['vehiculos_5min']} vehículos en los próximos 5 minutos "
                f"({'tendencia creciente' if pred['pendiente'] > 0 else 'tendencia decreciente o estable'}). "
                f"Nota: estimación de corto plazo basada en regresión lineal simple."
            )

        # 13. Conclusión
        lines.append(
            f"\nCONCLUSIÓN GENERAL: Durante los {int(m['duration_seconds'])} segundos analizados, "
            f"se registraron {m['total']} vehículos con un flujo {nivel}. "
            f"El vehículo predominante fue '{most_c}' ({pct[most_c]:.1f}%). "
            f"El comportamiento fue {patron}, con el mayor flujo en el segundo {m['peak_sec']}."
        )

        self.texto_analisis = "\n".join(lines)

    # ── helpers ───────────────────────────────────────────────────────────────

    def _analizar_tercios(self, secs, time_y):
        """Divide el video en 3 franjas iguales y compara el tráfico en cada una."""
        if len(secs) < 3:
            return None

        n = len(secs)
        corte1, corte2 = n // 3, (2 * n) // 3

        def resumen_tercio(y_slice, secs_slice):
            return {
                "total":    sum(y_slice),
                "promedio": np.mean(y_slice) if y_slice else 0,
                "inicio":   str(timedelta(seconds=secs_slice[0])),
                "fin":      str(timedelta(seconds=secs_slice[-1])),
            }

        t0 = resumen_tercio(time_y[:corte1],       secs[:corte1])
        t1 = resumen_tercio(time_y[corte1:corte2], secs[corte1:corte2])
        t2 = resumen_tercio(time_y[corte2:],       secs[corte2:])

        if t2["promedio"] > t0["promedio"] * 1.2:
            tendencia = "El tráfico mostró una tendencia creciente, con mayor actividad hacia el final del video."
        elif t2["promedio"] < t0["promedio"] * 0.8:
            tendencia = "El tráfico mostró una tendencia decreciente, con mayor actividad al inicio del video."
        elif t1["promedio"] > t0["promedio"] * 1.2 and t1["promedio"] > t2["promedio"] * 1.2:
            tendencia = "El tráfico fue más intenso en la franja central del video, disminuyendo hacia los extremos."
        else:
            tendencia = "El tráfico se distribuyó de forma relativamente uniforme a lo largo del video."

        return {0: t0, 1: t1, 2: t2, "tendencia": tendencia}

    def _detectar_anomalias(self, secs, time_y):
        """Detecta segundos con flujo anormalmente alto (más de 2 desviaciones estándar)."""
        if len(time_y) < 4:
            return []

        media      = np.mean(time_y)
        desviacion = np.std(time_y)
        umbral     = media + (2 * desviacion)

        anomalias = [
            {"seg": seg, "valor": valor, "exceso": round(valor - media, 2)}
            for seg, valor in zip(secs, time_y)
            if valor > umbral
        ]
        return sorted(anomalias, key=lambda x: x["valor"], reverse=True)

    def _calcular_via_info(self, num_carriles):
        ancho_estimado = round(num_carriles * 3.25, 2)
        if num_carriles <= 2:
            clasificacion = "calle local"
        elif num_carriles <= 4:
            clasificacion = "vía principal"
        else:
            clasificacion = "avenida principal"
        return {
            "num_carriles":    num_carriles,
            "ancho_estimado":  ancho_estimado,
            "clasificacion":   clasificacion,
        }

    def _nivel_trafico(self, veh_por_min, num_carriles=1):
        if num_carriles <= 1:
            bajo, moderado = 8, 20
        elif num_carriles == 2:
            bajo, moderado = 15, 35
        elif num_carriles == 3:
            bajo, moderado = 25, 55
        else:  # 4+
            bajo, moderado = 40, 80

        if veh_por_min < bajo:
            return "BAJO", "El flujo vehicular fue bajo, con poca actividad en la vía."
        elif veh_por_min < moderado:
            return "MODERADO", "Se registró un flujo moderado, con actividad constante pero sin saturación."
        else:
            return "ALTO", "El flujo vehicular fue alto, indicando una vía con alta demanda."

    def _tipo_via(self, pct):
        if pct["truck"] > 40:
            return "una vía de uso mixto o industrial, con alta presencia de carga pesada."
        elif pct["motorcycle"] > 50:
            return "una vía urbana con predominancia de motocicletas."
        elif pct["car"] > 60:
            return "una vía principalmente residencial o comercial."
        else:
            return "una vía mixta sin un tipo de vehículo dominante claro."

    def _patron_temporal(self, cv):
        if cv < 30:
            return "constante y uniforme", "No se observaron picos abruptos; flujo estable."
        elif cv < 60:
            return "moderadamente variable", "Hubo variaciones pero sin cambios extremos."
        else:
            return "muy irregular con picos pronunciados", "Tráfico intermitente con períodos de calma."

    def _calcular_iov(self, conteo, duration_seconds, num_carriles=1):
        """
        Índice de Ocupación de la Vía (estimado).
        Asigna un peso por clase según impacto relativo en la vía.
        El nivel se clasifica sobre el total ponderado (no por segundo)
        con umbrales ajustados al número de carriles.
        """
        PESOS = {"car": 1.0, "motorcycle": 0.5, "truck": 3.0, "bus": 2.5}
        if duration_seconds <= 0:
            return None

        valor_total   = sum(conteo.get(c, 0) * PESOS.get(c, 1.0) for c in conteo)
        valor_por_seg = valor_total / duration_seconds

        # Umbrales sobre total ponderado ≈ 1.25× umbrales de tráfico por carriles
        if num_carriles <= 1:
            bajo, moderado = 10, 25
        elif num_carriles == 2:
            bajo, moderado = 18, 44
        elif num_carriles == 3:
            bajo, moderado = 31, 69
        else:
            bajo, moderado = 50, 100

        if valor_total < bajo:
            nivel = "BAJO"
        elif valor_total < moderado:
            nivel = "MODERADO"
        else:
            nivel = "ALTO"

        return {
            "valor":  round(valor_por_seg, 3),
            "nivel":  nivel,
            "total":  round(valor_total, 2),
        }

    def _predecir_flujo(self, secs, time_y):
        """
        Predicción de corto plazo usando regresión lineal (numpy.polyfit).
        Proyecta el flujo esperado en los próximos 5 minutos (300 segundos).
        """
        if len(secs) < 5:
            return None

        coefs = np.polyfit(secs, time_y, 1)          # grado 1 → lineal
        pendiente, intercepto = coefs

        ultimo_seg     = secs[-1]
        secs_futuros   = [ultimo_seg + i for i in range(1, 301)]
        vals_futuros   = [max(0, pendiente * s + intercepto) for s in secs_futuros]
        total_5min     = round(sum(vals_futuros))

        return {
            "pendiente":       round(pendiente, 4),
            "vehiculos_5min":  total_5min,
            "ultimo_seg":      ultimo_seg,
        }
