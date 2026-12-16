from pathlib import Path
from datetime import datetime
import sqlite3
import uuid
import csv
import io
import json

from flask import Flask, render_template, request, redirect, url_for, flash, send_file, jsonify
from ultralytics import YOLO
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "change-this-secret-key-for-local-development"

ROOT = Path(__file__).resolve().parent
MODEL_PATH = Path(r"C:/Users/Fransisca M K/Desktop/Novel/programing/coffee_beans_defect.v2i.yolov8/runs/detect/coffee_retrain_mosaic/weights/best.pt")
UPLOAD_FOLDER = ROOT / "static" / "uploads"
RESULT_FOLDER = ROOT / "static" / "results"
DB_PATH = ROOT / "coffee_history.db"
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

DEFECT_EXPLANATIONS = {
    "Black": {
        "penyebab": "Fermentasi berlebih akibat mikroorganisme atau panen buah yang belum matang.",
        "dampak": "Menimbulkan rasa fermentasi, apek, atau earthy yang merusak cita rasa."
    },
    "Broken Chipped": {
        "penyebab": "Proses pengupasan (hulling) yang tidak sempurna atau mesin yang kurang terkalibrasi.",
        "dampak": "Area pecah menjadi pintu masuk jamur/bakteri, memicu off-flavor saat disangrai."
    },
    "Insect Damage": {
        "penyebab": "Serangan hama Penggerek Buah Kopi (Hypothenemus hampei) yang menggerek biji.",
        "dampak": "Menurunkan mutu secara drastis, menimbulkan rasa smoky, earthy, atau musty."
    },
    "Good": {
        "penyebab": "Biji berkembang penuh, dipetik matang, tanpa cacat fisik.",
        "dampak": "Menghasilkan profil rasa khas kopi tanpa kontaminasi off-flavor."
    }
}

UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
RESULT_FOLDER.mkdir(parents=True, exist_ok=True)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024


def init_db():
    with sqlite3.connect(DB_PATH) as conn:

        # Tabel riwayat pemeriksaan
        conn.execute("""
            CREATE TABLE IF NOT EXISTS scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                original_name TEXT NOT NULL,
                upload_file TEXT NOT NULL,
                result_file TEXT NOT NULL,
                confidence REAL NOT NULL,
                detection_count INTEGER NOT NULL,
                detections_json TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL
            )
        """)

        conn.execute("""
            INSERT OR IGNORE INTO app_settings
            (setting_key, setting_value)
            VALUES
            ('confidence', '25'),
            ('imgsz', '640')
        """)

        conn.commit()


def get_app_settings():
    defaults = {
        "confidence": 25,
        "imgsz": 640
    }

    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT setting_key, setting_value FROM app_settings"
        ).fetchall()

    settings = defaults.copy()

    for key, value in rows:
        if key in settings:
            try:
                settings[key] = int(value)
            except (ValueError, TypeError):
                pass

    # Validasi nilai agar tetap dalam batas yang diizinkan
    settings["confidence"] = max(
        5, min(settings["confidence"], 95)
    )

    if settings["imgsz"] not in [320, 640, 960, 1280]:
        settings["imgsz"] = 640

    return settings


def save_app_settings(confidence, imgsz):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT OR REPLACE INTO app_settings
            (setting_key, setting_value)
            VALUES ('confidence', ?)
        """, (str(confidence),))

        conn.execute("""
            INSERT OR REPLACE INTO app_settings
            (setting_key, setting_value)
            VALUES ('imgsz', ?)
        """, (str(imgsz),))

        conn.commit()


def get_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"File model tidak ditemukan di: {MODEL_PATH}\n"
            "Pastikan training sudah selesai dan path-nya benar."
        )
    print(f"Model dimuat dari: {MODEL_PATH}")
    return YOLO(str(MODEL_PATH))


def allowed_file(filename):
    return Path(filename).suffix.lower() in ALLOWED_EXTENSIONS


def read_history(limit=100):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM scans ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    history = []
    for row in rows:
        item = dict(row)
        try:
            item["detections"] = json.loads(item.pop("detections_json"))
        except Exception:
            item["detections"] = []
        history.append(item)
    return history


# =========================
# Inisialisasi saat startup
# =========================
init_db()
model = get_model()


@app.route("/", methods=["GET"])
def index():
    history = read_history()
    total_scans = len(history)
    total_objects = sum(item["detection_count"] for item in history)
    latest = history[:5]
    class_totals = {}
    for item in history:
        for det in item["detections"]:
            class_totals[det["name"]] = class_totals.get(det["name"], 0) + 1
    return render_template(
        "index.html",
        page="home",
        history=latest,
        total_scans=total_scans,
        total_objects=total_objects,
        class_totals=class_totals,
        model_name="YOLOv8n",
    )


@app.route("/scan", methods=["GET", "POST"])
def scan():

    if request.method == "GET":
        settings_data = get_app_settings()

        return render_template(
            "index.html",
            page="scan",
            confidence_default=settings_data["confidence"]
        )

    file = request.files.get("image")

    if not file or not file.filename:
        flash("Pilih foto biji kopi terlebih dahulu.", "error")
        return redirect(url_for("scan"))

    if not allowed_file(file.filename):
        flash("Format yang didukung: JPG, JPEG, PNG, atau WEBP.", "error")
        return redirect(url_for("scan"))

    settings_data = get_app_settings()

    try:
        confidence_percent = int(
            request.form.get(
                "confidence",
                str(settings_data["confidence"])
            )
        )

        confidence_percent = max(
            5, min(confidence_percent, 95)
        )

    except (ValueError, TypeError):
        confidence_percent = settings_data["confidence"]

    confidence = confidence_percent / 100

    imgsz = settings_data["imgsz"]

    original_name = secure_filename(file.filename) or "coffee-image.jpg"
    extension = Path(original_name).suffix.lower() or ".jpg"
    unique_name = f"{uuid.uuid4().hex}{extension}"
    result_name = f"{Path(unique_name).stem}_result.jpg"

    upload_path = UPLOAD_FOLDER / unique_name
    result_path = RESULT_FOLDER / result_name

    file.save(upload_path)

    try:
        results = model.predict(
            source=str(upload_path),
            imgsz=imgsz,
            conf=confidence,
            iou=0.4,
            device="cpu",
            verbose=False
        )

        result = results[0]
        detections = []
        boxes = result.boxes
        num_boxes = len(boxes)

        if num_boxes == 0:
            if upload_path.exists(): upload_path.unlink()
            flash("Tidak ada biji kopi terdeteksi pada gambar. Pastikan foto berisi biji kopi.", "error")
            return redirect(url_for("scan"))
        
        confidences = [float(box.conf[0].item()) for box in boxes]
        max_conf = max(confidences)

        if max_conf < 0.50:
            if upload_path.exists(): upload_path.unlink()
            flash(f"Gambar tidak dikenali sebagai biji kopi (Keyakinan model hanya {max_conf*100:.1f}%). Coba foto yang lebih jelas.", "error")
            return redirect(url_for("scan"))
        
        for box in boxes:
            class_id = int(box.cls[0].item())
            score = float(box.conf[0].item())
            coords = [round(float(x), 1) for x in box.xyxy[0].tolist()]
            detections.append({
                "name": result.names[class_id],
                "confidence": round(score * 100, 2),
                "box": coords
            })

        summary_explanations = []
        seen_classes = set()
        for det in detections:
            if det["name"] not in seen_classes:
                seen_classes.add(det["name"])
                if det["name"] in DEFECT_EXPLANATIONS:
                    summary_explanations.append({
                        "kelas": det["name"],
                        **DEFECT_EXPLANATIONS[det["name"]]
                    })

        result.save(filename=str(result_path))

        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        created_at = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.execute(
                """
                INSERT INTO scans
                (created_at, original_name, upload_file,
                 result_file, confidence, detection_count,
                 detections_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    original_name,
                    unique_name,
                    result_name,
                    confidence,
                    len(detections),
                    json.dumps(detections, ensure_ascii=False)
                )
            )

            scan_id = cursor.lastrowid
            conn.commit()

        return render_template(
            "index.html",
            page="result",
            result_image=f"results/{result_name}",
            original_image=f"uploads/{unique_name}",
            detections=detections,
            confidence=confidence,
            created_at=created_at,
            scan_id=scan_id,
            original_name=original_name,
            summary_explanations=summary_explanations
        )

    except Exception:
        app.logger.exception("Prediksi YOLO gagal")

        flash(
            "Prediksi gagal. Periksa pesan error pada terminal VS Code.",
            "error"
        )

        return redirect(url_for("scan"))


@app.route("/history")
def history_page():
    history = []

    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row

            rows = conn.execute("""
                SELECT *
                FROM scans
                ORDER BY id DESC
            """).fetchall()

            for row in rows:
                item = dict(row)

                try:
                    item["detections"] = json.loads(
                        item.get("detections_json") or "[]"
                    )
                except (json.JSONDecodeError, TypeError):
                    item["detections"] = []

                history.append(item)

    except Exception:
        app.logger.exception("Gagal mengambil riwayat scan")
        flash("Gagal memuat riwayat pemeriksaan.", "error")

    return render_template(
        "index.html",
        page="history",
        history=history
    )


@app.route("/history/<int:scan_id>")
def history_detail(scan_id):
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM scans WHERE id = ?", (scan_id,)).fetchone()
    if not row:
        flash("Data riwayat tidak ditemukan.", "error")
        return redirect(url_for("history_page"))
    item = dict(row)
    detections = json.loads(item["detections_json"])
    return render_template(
        "index.html",
        page="result",
        result_image=f"results/{item['result_file']}",
        original_image=f"uploads/{item['upload_file']}",
        detections=detections,
        confidence=item["confidence"],
        created_at=item["created_at"],
        scan_id=item["id"],
        original_name=item["original_name"],
    )


@app.route("/history/export")
def export_history():
    history = read_history(limit=10000)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Waktu", "Nama File", "Jumlah Objek", "Kelas Terdeteksi", "Confidence Threshold"])
    for item in history:
        classes = ", ".join(
            f"{d['name']} ({d['confidence']}%)" for d in item["detections"]
        )
        writer.writerow([
            item["id"], item["created_at"], item["original_name"],
            item["detection_count"], classes, item["confidence"]
        ])
    mem = io.BytesIO(output.getvalue().encode("utf-8-sig"))
    mem.seek(0)
    return send_file(
        mem, mimetype="text/csv", as_attachment=True,
        download_name="riwayat_deteksi_kopi.csv"
    )


@app.route("/guide")
def guide():
    return render_template("index.html", page="guide")


@app.route("/settings", methods=["GET", "POST"])
def settings():

    if request.method == "POST":

        if request.form.get("action") == "reset":
            save_app_settings(
                confidence=25,
                imgsz=640
            )

            flash(
                "Pengaturan berhasil direset.",
                "success"
            )

            return redirect(url_for("settings"))

        try:
            confidence = int(
                request.form.get("confidence", "25")
            )

            imgsz = int(
                request.form.get("imgsz", "640")
            )

            if not 5 <= confidence <= 95:
                raise ValueError("Confidence tidak valid.")

            if imgsz not in [320, 640, 960, 1280]:
                raise ValueError("Resolusi tidak valid.")

            save_app_settings(
                confidence=confidence,
                imgsz=imgsz
            )

            flash(
                "Pengaturan berhasil disimpan.",
                "success"
            )

        except (ValueError, TypeError):
            flash(
                "Pengaturan tidak valid.",
                "error"
            )

        return redirect(url_for("settings"))

    settings_data = get_app_settings()

    return render_template(
        "index.html",
        page="settings",
        settings_data=settings_data,
        model_name="YOLOv8n",
        model_classes=[
            "Black",
            "Broken Chipped",
            "Good",
            "Insect Damage"
        ]
    )

@app.route("/profile")
def profile():
    return render_template("index.html", page="profile")


@app.errorhandler(413)
def too_large(_error):
    flash("Ukuran gambar terlalu besar. Maksimal 10 MB.", "error")
    return redirect(url_for("scan"))

@app.route("/history/delete/<int:scan_id>", methods=["POST"])
def delete_history(scan_id):
    with sqlite3.connect(DB_PATH) as conn:
        # Ambil nama file dulu, buat hapus file fisik
        row = conn.execute(
            "SELECT upload_file, result_file FROM scans WHERE id = ?",
            (scan_id,)
        ).fetchone()

        if not row:
            flash("Data riwayat tidak ditemukan.", "error")
            return redirect(url_for("history_page"))

        upload_file, result_file = row

        # Hapus dari database
        conn.execute("DELETE FROM scans WHERE id = ?", (scan_id,))
        conn.commit()

    try:
        upload_path = UPLOAD_FOLDER / upload_file
        result_path = RESULT_FOLDER / result_file
        if upload_path.exists():
            upload_path.unlink()
        if result_path.exists():
            result_path.unlink()
    except Exception:
        app.logger.exception("Gagal menghapus file fisik")

    flash("Riwayat berhasil dihapus.", "success")
    return redirect(url_for("history_page"))

if __name__ == "__main__":
    app.run(debug=True)