import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import matplotlib.patches as mpatches
from config import CLASES, COLORES, BAR_PATH, HBAR_PATH, PIE_PATH, TIME_PATH, STACK_PATH


class Graficador:
    """Genera y guarda todas las gráficas del reporte."""

    def __init__(self):
        self.rutas = {
            "bar":   BAR_PATH,
            "gauge": HBAR_PATH,   # reutilizamos la misma ruta para no cambiar config
            "pie":   PIE_PATH,
            "time":  TIME_PATH,
            "stack": STACK_PATH,
        }

    def generar_todas(self, conteo_por_clase, conteo_por_segundo, metricas):
        """
        Genera las 5 gráficas y las guarda en disco.
        Retorna el dict de rutas.
        """
        valores     = [conteo_por_clase[c] for c in CLASES]
        secs_sorted = metricas["secs_sorted"]
        time_y      = metricas["time_y"]

        self._barras_verticales(valores)
        self._gauge_trafico(
            metricas.get("nivel_trafico", "BAJO"),
            metricas["total"],
            metricas.get("via_info", {}).get("num_carriles", 1),
        )
        self._donut(valores)
        self._serie_temporal(secs_sorted, time_y, metricas["peak_sec"])
        self._stacked(secs_sorted, conteo_por_segundo)

        print(f"Gráficas guardadas en disco.")
        return self.rutas

    # ── gráficas ──────────────────────────────────────────────────────────────

    def _barras_verticales(self, valores):
        fig, ax = plt.subplots(figsize=(8, 5))
        bars = ax.bar(CLASES, valores, color=COLORES, width=0.5, zorder=3)
        for bar, val in zip(bars, valores):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.3,
                    str(val), ha='center', va='bottom', fontweight='bold', fontsize=12)
        ax.set_title("Conteo por tipo de vehículo", pad=15)
        ax.set_xlabel("Clase")
        ax.set_ylabel("Cantidad")
        ax.yaxis.set_major_locator(ticker.MaxNLocator(integer=True))
        plt.tight_layout()
        plt.savefig(self.rutas["bar"], dpi=150)
        plt.close()

    def _gauge_trafico(self, nivel, total_vehiculos, num_carriles=1):
        """Velocímetro semicircular que muestra el nivel de tráfico."""
        colores_nivel = {"BAJO": "#10B981", "MODERADO": "#F59E0B", "ALTO": "#EF4444"}
        # Escala máxima del gauge según carriles (= umbral ALTO × 2)
        if num_carriles <= 1:
            escala_max = 40
        elif num_carriles == 2:
            escala_max = 70
        elif num_carriles == 3:
            escala_max = 110
        else:
            escala_max = 160

        fig, ax = plt.subplots(figsize=(8, 4.5), subplot_kw={"aspect": "equal"})
        ax.set_xlim(-1.3, 1.3)
        ax.set_ylim(-0.3, 1.2)
        ax.axis("off")

        # Arcos de fondo (segmentos del gauge)
        segmentos = [
            (180, 240, "#10B981", "BAJO"),    # 240°→180° (izq a centro)
            (120, 180, "#F59E0B", "MODERADO"),
            (60,  120, "#EF4444", "ALTO"),
        ]
        for ang_fin, ang_ini, color, etiqueta in segmentos:
            theta = np.linspace(np.radians(ang_ini), np.radians(ang_fin), 100)
            # arco exterior
            ax.fill_between(
                np.cos(theta), np.sin(theta) * 0,
                np.sin(theta),
                alpha=0.15 if etiqueta != nivel else 0.9,
                color=color,
            )
            # línea del arco
            ax.plot(np.cos(theta), np.sin(theta), color=color,
                    linewidth=10 if etiqueta == nivel else 4,
                    solid_capstyle="round")
            # etiqueta
            mid = np.radians((ang_ini + ang_fin) / 2)
            ax.text(np.cos(mid) * 1.18, np.sin(mid) * 1.18, etiqueta,
                    ha="center", va="center", fontsize=8,
                    fontweight="bold" if etiqueta == nivel else "normal",
                    color=color)

        # Aguja
        valor_normalizado = min(total_vehiculos, escala_max) / escala_max
        angulo_aguja = np.radians(180 - valor_normalizado * 120)
        ax.annotate("", xy=(np.cos(angulo_aguja) * 0.85, np.sin(angulo_aguja) * 0.85),
                    xytext=(0, 0),
                    arrowprops=dict(arrowstyle="-|>", color="#1E293B",
                                    lw=2.5, mutation_scale=18))
        ax.add_patch(mpatches.Circle((0, 0), 0.06, color="#1E293B", zorder=5))

        # Texto central
        color_nivel = colores_nivel[nivel]
        ax.text(0, -0.15, nivel, ha="center", va="center", fontsize=16,
                fontweight="bold", color=color_nivel)
        ax.text(0, -0.27, f"{total_vehiculos} vehículos detectados", ha="center", va="center",
                fontsize=10, color="#64748B")

        ax.set_title("Nivel de Tráfico Detectado", pad=10)
        plt.tight_layout()
        plt.savefig(self.rutas["gauge"], dpi=150, bbox_inches="tight")
        plt.close()

    def _donut(self, valores):
        fig, ax = plt.subplots(figsize=(6, 6))
        _, _, autotexts = ax.pie(
            valores, labels=CLASES, colors=COLORES,
            autopct=lambda p: f'{p:.1f}%\n({int(round(p * sum(valores) / 100))})' if sum(valores) > 0 else '',
            startangle=90, pctdistance=0.75,
            wedgeprops=dict(width=0.6, edgecolor='white', linewidth=2)
        )
        for t in autotexts:
            t.set_fontsize(10)
            t.set_fontweight("bold")
        ax.set_title("Distribución porcentual por clase", pad=15)
        plt.tight_layout()
        plt.savefig(self.rutas["pie"], dpi=150)
        plt.close()

    def _serie_temporal(self, secs_sorted, time_y, peak_sec):
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.fill_between(secs_sorted, time_y, alpha=0.15, color="#3B82F6")
        ax.plot(secs_sorted, time_y, color="#3B82F6", linewidth=2, marker='o',
                markersize=4, markerfacecolor='white', markeredgewidth=1.5, zorder=3)

        # ── Línea de promedio ──────────────────────────────────────────────────
        if time_y:
            promedio = np.mean(time_y)
            ax.axhline(y=promedio, color="#94A3B8", linestyle='--', linewidth=1.5,
                       label=f"Promedio: {promedio:.2f} veh/seg", zorder=2)

        if peak_sec is not None:
            ax.axvline(x=peak_sec, color="#EF4444", linestyle='--',
                       linewidth=1.5, label=f"Pico: seg {peak_sec}")

        ax.legend()
        ax.set_title("Vehículos nuevos detectados por segundo", pad=15)
        ax.set_xlabel("Tiempo (segundos)")
        ax.set_ylabel("Nuevos vehículos")
        ax.yaxis.set_major_locator(ticker.MaxNLocator(integer=True))
        plt.tight_layout()
        plt.savefig(self.rutas["time"], dpi=150)
        plt.close()

    def _stacked(self, secs_sorted, conteo_por_segundo):
        fig, ax = plt.subplots(figsize=(12, 4))
        bottom = [0] * len(secs_sorted)
        for i, clase in enumerate(CLASES):
            vals = [conteo_por_segundo[s].get(clase, 0) for s in secs_sorted]
            ax.bar(secs_sorted, vals, bottom=bottom, label=clase,
                   color=COLORES[i], alpha=0.85, zorder=3)
            bottom = [b + v for b, v in zip(bottom, vals)]
        ax.set_title("Detecciones por clase a lo largo del tiempo", pad=15)
        ax.set_xlabel("Tiempo (segundos)")
        ax.set_ylabel("Vehículos nuevos")
        ax.legend()
        ax.yaxis.set_major_locator(ticker.MaxNLocator(integer=True))
        plt.tight_layout()
        plt.savefig(self.rutas["stack"], dpi=150)
        plt.close()
