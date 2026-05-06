import os
import threading
import time
from datetime import datetime

import cv2  # type: ignore
import pygame  # type: ignore
import requests  # type: ignore
from dotenv import load_dotenv  # type: ignore
from flask import Flask, Response  # type: ignore
from ultralytics import YOLO  # type: ignore

load_dotenv()

# Configuration
CAMERA_INDEX = int(os.getenv("CAMERA_INDEX", 0))
CAMERA_WIDTH = int(os.getenv("CAMERA_WIDTH", 640))
CAMERA_HEIGHT = int(os.getenv("CAMERA_HEIGHT", 480))
CAMERA_FPS = int(os.getenv("CAMERA_FPS", 30))

FIRE_CONF_THRESHOLD = float(os.getenv("FIRE_CONFIDENCE", 0.55))
DETECTION_THRESHOLD_FIRE = float(os.getenv("FIRE_DURATION", 1.5))
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:5000/alerts")

STREAM_FPS = int(os.getenv("STREAM_FPS", 20))
STREAM_INTERVAL = 1.0 / max(1, STREAM_FPS)
STREAM_WIDTH = int(os.getenv("STREAM_WIDTH", 640))
JPEG_QUALITY = int(os.getenv("JPEG_QUALITY", 70))

AI_FPS = int(os.getenv("AI_FPS", 4))
AI_INTERVAL = 1.0 / max(1, AI_FPS)
INFERENCE_SIZE = int(os.getenv("INFERENCE_SIZE", 256))
DETECTION_OVERLAY_TTL = float(os.getenv("DETECTION_OVERLAY_TTL", 1.0))
TORCH_THREADS = int(os.getenv("TORCH_THREADS", 2))

try:
    import torch  # type: ignore

    torch.set_num_threads(max(1, TORCH_THREADS))
except Exception:
    pass

try:
    cv2.setNumThreads(1)
except Exception:
    pass

# Shared state
capture_lock = threading.Lock()
detection_lock = threading.Lock()

latest_frame = None
latest_fire_boxes = []
latest_detection_time = 0.0
latest_ai_latency_ms = 0.0
latest_fire_count = 0
latest_threshold_frames = max(1, int(DETECTION_THRESHOLD_FIRE * max(1, AI_FPS)))
running = True


try:
    pygame.mixer.init()
except Exception:
    pass


def play_alert_sound():
    try:
        if os.path.exists("alert_sound.mp3"):
            pygame.mixer.music.load("alert_sound.mp3")
            pygame.mixer.music.play()
    except Exception:
        pass


def draw_overlay(frame, fire_boxes, fire_count, threshold_frames, ai_latency_ms, stale=False):
    for x1, y1, x2, y2, conf in fire_boxes:
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
        cv2.putText(
            frame,
            f"FIRE {conf * 100:.0f}%",
            (x1, max(20, y1 - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 0, 255),
            2,
        )

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (350, 92), (20, 20, 20), -1)
    cv2.addWeighted(overlay, 0.45, frame, 0.55, 0, frame)

    cv2.putText(
        frame,
        "EDGE HUB AI - LOW LATENCY",
        (10, 25),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (0, 255, 255),
        1,
    )

    status = "ALERT" if fire_count > 0 and not stale else "CLEAR"
    if stale:
        status = "AI WARMING"

    cv2.putText(
        frame,
        f"FIRE: {status} ({fire_count}/{threshold_frames})",
        (10, 55),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (0, 0, 255) if fire_count > 0 and not stale else (120, 120, 120),
        1,
    )
    cv2.putText(
        frame,
        f"AI: {ai_latency_ms:.0f}ms  STREAM: {STREAM_FPS}fps",
        (10, 78),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (180, 180, 180),
        1,
    )
    return frame


def camera_capture_thread():
    global latest_frame, running

    cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print(f"[CAPTURE] ERROR: Cannot open camera index {CAMERA_INDEX}")
        running = False
        return

    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, CAMERA_FPS)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    print(
        f"[CAPTURE] Camera opened "
        f"({int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x"
        f"{int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))} "
        f"@ {cap.get(cv2.CAP_PROP_FPS):.0f}fps)"
    )

    while running:
        ret, frame = cap.read()
        if not ret:
            print("[CAPTURE] Failed to grab frame, retrying...")
            time.sleep(0.01)
            continue

        with capture_lock:
            latest_frame = frame

    cap.release()
    print("[CAPTURE] Thread stopped.")


def ai_processing_thread():
    global latest_ai_latency_ms, latest_detection_time, latest_fire_boxes
    global latest_fire_count, latest_frame, latest_threshold_frames, running

    model_path = "optimized150.pt"
    if not os.path.exists(model_path):
        print(f"[AI] CRITICAL: Model '{model_path}' not found. AI thread exiting.")
        running = False
        return

    model = YOLO(model_path)
    try:
        model.fuse()
    except Exception:
        pass

    fire_frames = 0
    threshold_frames = max(1, int(DETECTION_THRESHOLD_FIRE * max(1, AI_FPS)))
    alert_triggered = False
    last_alert_time = 0.0
    alert_cooldown = 10.0

    def report_event(event_type, conf, img_path):
        try:
            with open(img_path, "rb") as f:
                files = {"image": (os.path.basename(img_path), f, "image/jpeg")}
                data = {
                    "event_type": event_type,
                    "confidence": conf,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
                requests.post(BACKEND_URL, data=data, files=files, timeout=5)
            print(f"[AI] >>> Reported {event_type} event to backend.")
        except Exception as e:
            print(f"[AI] Error reporting to backend: {e}")

    print(f"[AI] Thread started. AI_FPS={AI_FPS}, imgsz={INFERENCE_SIZE}")

    while running:
        t_start = time.monotonic()

        frame_to_process = None
        with capture_lock:
            if latest_frame is not None:
                frame_to_process = latest_frame.copy()

        if frame_to_process is None:
            time.sleep(0.005)
            continue

        results = model.predict(
            source=frame_to_process,
            imgsz=INFERENCE_SIZE,
            conf=0.5,
            show=False,
            verbose=False,
        )

        fire_boxes = []
        max_conf = 0.0

        if results and len(results) > 0:
            boxes = results[0].boxes
            if boxes is not None:
                for box in boxes:
                    class_index = int(box.cls.item())
                    confidence = float(box.conf.item())
                    if class_index == 0 and confidence >= FIRE_CONF_THRESHOLD:
                        x1, y1, x2, y2 = box.xyxy[0].tolist()
                        fire_boxes.append(
                            (
                                int(max(0, x1)),
                                int(max(0, y1)),
                                int(max(0, x2)),
                                int(max(0, y2)),
                                confidence,
                            )
                        )

        if fire_boxes:
            fire_frames += 1
            max_conf = max(box[4] for box in fire_boxes)
        else:
            fire_frames = 0

        ai_latency_ms = (time.monotonic() - t_start) * 1000
        with detection_lock:
            latest_fire_boxes = fire_boxes
            latest_detection_time = time.monotonic()
            latest_ai_latency_ms = ai_latency_ms
            latest_fire_count = fire_frames
            latest_threshold_frames = threshold_frames

        if fire_frames >= threshold_frames and not alert_triggered:
            ts = datetime.now().strftime("%Y%m%d-%H%M%S")
            path = f"fire_{ts}.jpg"
            annotated = draw_overlay(
                frame_to_process.copy(),
                fire_boxes,
                fire_frames,
                threshold_frames,
                ai_latency_ms,
            )
            cv2.imwrite(path, annotated)
            play_alert_sound()
            threading.Thread(
                target=report_event,
                args=("FIRE", max_conf, path),
                daemon=True,
            ).start()
            alert_triggered = True
            last_alert_time = time.monotonic()
            fire_frames = 0
            print(f"[AI] Alert sent. Cooldown started ({alert_cooldown}s).")

        cooldown_elapsed = (time.monotonic() - last_alert_time) >= alert_cooldown
        if alert_triggered and cooldown_elapsed and fire_frames < threshold_frames:
            alert_triggered = False
            print("[AI] Cooldown complete, returning to monitoring state.")

        elapsed = time.monotonic() - t_start
        sleep_t = AI_INTERVAL - elapsed
        if sleep_t > 0:
            time.sleep(sleep_t)

    print("[AI] Thread stopped.")


flask_app = Flask(__name__)


@flask_app.route("/video_feed")
def video_feed():
    def generate():
        global latest_frame, running
        last_encode_time = 0.0

        while running:
            now = time.monotonic()
            wait = STREAM_INTERVAL - (now - last_encode_time)
            if wait > 0:
                time.sleep(wait)

            frame_to_stream = None
            with capture_lock:
                if latest_frame is not None:
                    frame_to_stream = latest_frame.copy()

            if frame_to_stream is None:
                continue

            with detection_lock:
                fire_boxes = list(latest_fire_boxes)
                detection_age = (
                    time.monotonic() - latest_detection_time
                    if latest_detection_time
                    else 999
                )
                ai_latency_ms = latest_ai_latency_ms
                fire_count = latest_fire_count
                threshold_frames = latest_threshold_frames

            stale = detection_age > DETECTION_OVERLAY_TTL
            if stale:
                fire_boxes = []

            frame_to_stream = draw_overlay(
                frame_to_stream,
                fire_boxes,
                fire_count,
                threshold_frames,
                ai_latency_ms,
                stale=stale,
            )

            h, w = frame_to_stream.shape[:2]
            if w != STREAM_WIDTH:
                scale = STREAM_WIDTH / w
                new_h = int(h * scale)
                frame_to_stream = cv2.resize(
                    frame_to_stream,
                    (STREAM_WIDTH, new_h),
                    interpolation=cv2.INTER_LINEAR,
                )

            ok, encoded = cv2.imencode(
                ".jpg",
                frame_to_stream,
                [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY],
            )
            if not ok:
                continue

            last_encode_time = time.monotonic()
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n"
                + bytearray(encoded)
                + b"\r\n"
            )

    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")


if __name__ == "__main__":
    print(">>> EDGE-AI SPEED HUB: Multithreading Engine Initializing...")
    print(f"    Stream  : http://localhost:8000/video_feed ({STREAM_FPS} FPS target)")
    print(
        f"    AI rate : {AI_FPS} FPS | imgsz: {INFERENCE_SIZE} | "
        f"JPEG quality: {JPEG_QUALITY} | width: {STREAM_WIDTH}px"
    )

    camera_thread = threading.Thread(target=camera_capture_thread, daemon=True)
    ai_thread = threading.Thread(target=ai_processing_thread, daemon=True)

    camera_thread.start()
    ai_thread.start()

    try:
        flask_app.run(
            host="0.0.0.0",
            port=8000,
            debug=False,
            threaded=True,
            use_reloader=False,
        )
    except KeyboardInterrupt:
        print("Shutting down...")
    finally:
        running = False
        camera_thread.join(timeout=5)
        ai_thread.join(timeout=5)
        print("Application terminated.")
