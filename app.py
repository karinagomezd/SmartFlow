import os
import sys
import uuid
import queue
import threading
import cv2
from flask import Flask, request, jsonify, send_file, Response
from werkzeug.utils import secure_filename

# ── Apuntar al módulo del proyecto ────────────────────────────────────────────
BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
PROYECTO_DIR = os.path.join(BASE_DIR, "proyecto")
sys.path.insert(0, PROYECTO_DIR)

from business.detector            import Detector
from business.analizador          import Analizador
from business.graficador          import Graficador
from persistence.exportador_pdf   import ExportadorPDF
from persistence.exportador_excel import ExportadorExcel
from config import MODEL_PATH

# ── Carpetas de trabajo ───────────────────────────────────────────────────────
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
OUTPUT_FOLDER = os.path.join(BASE_DIR, "outputs")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"mp4", "avi", "mov", "mkv"}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024  # 500 MB

# Estado de los jobs en memoria
# frame_queue: cola de frames JPEG para el stream MJPEG
jobs = {}  # job_id → {"status": ..., "pdf": ..., "excel": ..., "frame_queue": Queue}


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def procesar_video(job_id, video_path, num_carriles=1, info_via=None):
    """Corre el pipeline completo en un hilo separado."""
    try:
        jobs[job_id]["status"] = "procesando"
        jobs[job_id]["conteo"] = {"car": 0, "motorcycle": 0, "truck": 0}
        jobs[job_id]["total"]  = 0

        pdf_path   = os.path.join(OUTPUT_FOLDER, f"{job_id}_reporte.pdf")
        excel_path = os.path.join(OUTPUT_FOLDER, f"{job_id}_conteo.xlsx")

        import matplotlib
        matplotlib.use("Agg")

        graficas = {
            "bar":   os.path.join(OUTPUT_FOLDER, f"{job_id}_bar.png"),
            "gauge": os.path.join(OUTPUT_FOLDER, f"{job_id}_gauge.png"),
            "pie":   os.path.join(OUTPUT_FOLDER, f"{job_id}_pie.png"),
            "time":  os.path.join(OUTPUT_FOLDER, f"{job_id}_time.png"),
            "stack": os.path.join(OUTPUT_FOLDER, f"{job_id}_stack.png"),
        }

        import config
        config.BAR_PATH   = graficas["bar"]
        config.HBAR_PATH  = graficas["gauge"]
        config.PIE_PATH   = graficas["pie"]
        config.TIME_PATH  = graficas["time"]
        config.STACK_PATH = graficas["stack"]
        config.PDF_PATH   = pdf_path
        config.EXCEL_PATH = excel_path
        config.VIDEO_PATH = video_path

        fq = jobs[job_id]["frame_queue"]

        def on_progress(conteo):
            jobs[job_id].update({"conteo": dict(conteo), "total": sum(conteo.values())})

        def on_frame(frame):
            # Codificar frame como JPEG y meterlo en la cola (max 2 frames en cola)
            ret, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            if ret:
                if fq.qsize() < 2:
                    fq.put(buf.tobytes())

        detector = Detector(MODEL_PATH)
        conteo_por_clase, conteo_por_segundo, duration = detector.procesar_video(
            video_path,
            progress_callback=on_progress,
            frame_callback=on_frame,
        )

        analizador = Analizador(conteo_por_clase, conteo_por_segundo, duration, num_carriles=num_carriles)
        metricas   = analizador.metricas
        texto      = analizador.texto_analisis

        graficador = Graficador()
        rutas      = graficador.generar_todas(conteo_por_clase, conteo_por_segundo, metricas)

        ExportadorPDF(pdf_path).generar(conteo_por_clase, metricas, texto, rutas, info_via=info_via)
        ExportadorExcel(excel_path).generar(conteo_por_clase, conteo_por_segundo, metricas, texto, rutas)

        jobs[job_id]["status"] = "listo"
        jobs[job_id]["pdf"]    = pdf_path
        jobs[job_id]["excel"]  = excel_path
        jobs[job_id]["nivel"]  = metricas.get("nivel_trafico", "N/A")
        jobs[job_id]["total"]  = metricas.get("total", 0)
        jobs[job_id]["conteo"] = conteo_por_clase

    except Exception as e:
        jobs[job_id]["status"] = "error"
        jobs[job_id]["error"]  = str(e)
    finally:
        # Señal de fin para el stream
        jobs[job_id]["frame_queue"].put(None)
        if os.path.exists(video_path):
            os.remove(video_path)


# ── Rutas ─────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    with open(os.path.join(BASE_DIR, "templates", "index.html"), encoding="utf-8") as f:
        return f.read()


@app.route("/upload", methods=["POST"])
def upload():
    if "video" not in request.files:
        return jsonify({"error": "No se recibió ningún archivo"}), 400

    file = request.files["video"]
    if file.filename == "" or not allowed_file(file.filename):
        return jsonify({"error": "Formato no soportado. Usa MP4, AVI, MOV o MKV"}), 400

    job_id     = str(uuid.uuid4())[:8]
    filename   = secure_filename(f"{job_id}_{file.filename}")
    video_path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(video_path)

    num_carriles = max(1, min(12, int(request.form.get('num_carriles', 1) or 1)))
    info_via = {
        "nombre_via":    request.form.get('nombre_via', '').strip(),
        "localidad":     request.form.get('localidad', '').strip(),
        "fecha_hora":    request.form.get('fecha_hora', '').strip(),
        "num_carriles":  num_carriles,
        "ancho_estimado": round(num_carriles * 3.25, 2),
    }
    jobs[job_id] = {"status": "en_cola", "frame_queue": queue.Queue()}
    hilo = threading.Thread(target=procesar_video, args=(job_id, video_path, num_carriles, info_via), daemon=True)
    hilo.start()

    return jsonify({"job_id": job_id})


@app.route("/stream/<job_id>")
def stream(job_id):
    """MJPEG stream: envía frames del video procesado por YOLOv8."""
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job no encontrado"}), 404

    def generate():
        fq = job["frame_queue"]
        while True:
            frame_bytes = fq.get()
            if frame_bytes is None:
                break  # procesamiento terminado
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )

    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/status/<job_id>")
def status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job no encontrado"}), 404
    # No serializar la queue
    return jsonify({k: v for k, v in job.items() if k != "frame_queue"})


@app.route("/download/<job_id>/<tipo>")
def download(job_id, tipo):
    job = jobs.get(job_id)
    if not job or job["status"] != "listo":
        return jsonify({"error": "Archivo no disponible"}), 404

    if tipo == "pdf":
        return send_file(job["pdf"], as_attachment=True,
                         download_name="smartflow_reporte.pdf")
    elif tipo == "excel":
        return send_file(job["excel"], as_attachment=True,
                         download_name="smartflow_conteo.xlsx")
    return jsonify({"error": "Tipo inválido"}), 400


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=5000)
