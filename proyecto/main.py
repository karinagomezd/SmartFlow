from config import VIDEO_PATH, MODEL_PATH, PDF_PATH, EXCEL_PATH, VERBOSE

from business.detector    import Detector
from business.analizador  import Analizador
from business.graficador  import Graficador
from persistence.exportador_pdf   import ExportadorPDF
from persistence.exportador_excel import ExportadorExcel


def main():

    # 1. Detección y tracking
    detector = Detector(MODEL_PATH)
    conteo_por_clase, conteo_por_segundo, duration = detector.procesar_video(VIDEO_PATH)

    # 2. Análisis e interpretación
    analizador = Analizador(conteo_por_clase, conteo_por_segundo, duration)
    metricas   = analizador.metricas
    texto      = analizador.texto_analisis

    if VERBOSE:
        print("\n--- ANÁLISIS ---")
        print(texto)

    # 3. Gráficas
    graficador     = Graficador()
    rutas_graficas = graficador.generar_todas(conteo_por_clase, conteo_por_segundo, metricas)

    # 4. Exportar resultados
    ExportadorPDF(PDF_PATH).generar(conteo_por_clase, metricas, texto, rutas_graficas)
    ExportadorExcel(EXCEL_PATH).generar(conteo_por_clase, conteo_por_segundo, metricas, texto, rutas_graficas)

    print("\n✓ Proceso completado.")
    print(f"  PDF:   {PDF_PATH}")
    print(f"  Excel: {EXCEL_PATH}")


if __name__ == "__main__":
    main()
