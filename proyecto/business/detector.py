import cv2
import time
from ultralytics import YOLO
from config import CLASES, CLASE_IDS, TRACKER_CFG, VERBOSE


class Detector:
    """Carga el modelo YOLO y procesa el video frame a frame."""

    def __init__(self, model_path):
        self.model      = YOLO(model_path)
        self.clases     = CLASES
        self.clase_ids  = CLASE_IDS
        self.tracker    = TRACKER_CFG

    def procesar_video(self, video_path, progress_callback=None, frame_callback=None):
        """
        Recorre el video, detecta y trackea vehículos.
        Retorna:
            conteo_por_clase   (dict)
            conteo_por_segundo (dict)
            duration_seconds   (float)
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise FileNotFoundError(f"No se pudo abrir el video: {video_path}")

        fps          = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) if cap.get(cv2.CAP_PROP_FRAME_COUNT) > 0 else None
        duration_seconds = (total_frames / fps) if total_frames else None

        if VERBOSE:
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            print(f"Video abierto — resolución: {w}x{h}, FPS={fps}, frames={total_frames}")

        conteo_por_clase   = {c: 0 for c in self.clases}
        vehiculos_vistos   = {}
        conteo_por_segundo = {}
        frame_idx          = 0
        start_time         = time.time()

        print("Iniciando procesamiento... (presiona 'q' para interrumpir)")

        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame_idx += 1

            # Detección
            try:
                results = self.model.track(frame, persist=True, tracker=self.tracker, verbose=False)
            except Exception as e:
                if VERBOSE:
                    print("ERROR en model.track():", e)
                try:
                    results = self.model(frame)
                except Exception as e2:
                    print("ERROR en fallback:", e2)
                    break

            if not results or not results[0].boxes:
                self._dibujar_hud(frame, conteo_por_clase)
                if frame_callback:
                    frame_callback(frame)
                else:
                    cv2.imshow("Conteo Avanzado", frame)
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        break
                continue

            # Procesar detecciones
            for box in results[0].boxes:
                cls_name = self._get_clase(box)
                if not cls_name:
                    continue

                x1, y1, x2, y2 = self._get_coords(box)
                track_id        = self._get_track_id(box)
                if track_id is None:
                    continue

                if track_id not in vehiculos_vistos:
                    cx  = (x1 + x2) // 2
                    cy  = (y1 + y2) // 2
                    sec = int(frame_idx / fps)

                    if not self._es_duplicado(cx, cy, vehiculos_vistos):
                        conteo_por_clase[cls_name] += 1
                        conteo_por_segundo.setdefault(sec, {c: 0 for c in self.clases})
                        conteo_por_segundo[sec][cls_name] += 1
                        if VERBOSE:
                            print(f"[frame {frame_idx} | sec {sec}] Nuevo {cls_name} -> id={track_id}")
                        if progress_callback:
                            progress_callback(conteo_por_clase)
                    elif VERBOSE:
                        print(f"[frame {frame_idx}] Duplicado ignorado: id={track_id} ({cls_name}) cerca de vehículo existente")

                    # Registrar siempre para no re-evaluar este ID en frames futuros
                    vehiculos_vistos[track_id] = {'cls': cls_name, 'first_sec': sec, 'cx': cx, 'cy': cy}

                cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 1)
                cv2.putText(frame, f"{cls_name}#{track_id}", (x1, y1 - 6),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 0), 1)

            # Enviar frame procesado al stream (si hay callback) o mostrar ventana
            self._dibujar_hud(frame, conteo_por_clase)
            if frame_callback:
                frame_callback(frame)
            else:
                cv2.imshow("Conteo Avanzado", frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    print("Interrumpido por usuario.")
                    break

        cap.release()
        cv2.destroyAllWindows()

        elapsed = time.time() - start_time
        duration = duration_seconds if duration_seconds else int(elapsed)

        return conteo_por_clase, conteo_por_segundo, duration

    # ── helpers privados ──────────────────────────────────────────────────────

    def _es_duplicado(self, cx, cy, vehiculos_vistos, umbral=50):
        """
        Devuelve True si ya existe en vehiculos_vistos algún vehículo cuyo
        centro esté a menos de `umbral` píxeles del punto (cx, cy).
        Sirve para evitar contar el mismo vehículo quieto al que ByteTrack
        reasignó un ID nuevo.
        """
        umbral_sq = umbral * umbral          # comparar con distancia² evita sqrt
        for v in vehiculos_vistos.values():
            dx = cx - v['cx']
            dy = cy - v['cy']
            if dx * dx + dy * dy < umbral_sq:
                return True
        return False

    def _get_clase(self, box):
        try:
            return self.clase_ids.get(int(box.cls[0]), None)
        except Exception:
            return None

    def _get_coords(self, box):
        try:
            xy = box.xyxy[0]
            return (int(xy[0].item()), int(xy[1].item()),
                    int(xy[2].item()), int(xy[3].item()))
        except Exception:
            return map(int, box.xyxy[0])

    def _get_track_id(self, box):
        try:
            tid = getattr(box, "id", None)
            if tid is None:
                return None
            val = tid[0]
            return int(val.cpu().item()) if hasattr(val, "cpu") else int(val)
        except Exception:
            return None

    def _dibujar_hud(self, frame, conteo_por_clase):
        y = 30
        for clase in self.clases:
            cv2.putText(frame, f"{clase}: {conteo_por_clase[clase]}", (10, y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            y += 30
        total = sum(conteo_por_clase.values())
        cv2.putText(frame, f"TOTAL: {total}", (10, y + 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
