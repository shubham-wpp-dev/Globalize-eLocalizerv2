import os
import uuid
import threading
from flask import Flask, request, jsonify, send_file, render_template # type: ignore
from werkzeug.exceptions import HTTPException
from core.ass_generator import generate_ass
from core.excel_parser import parse_excel
from core.doc_parser import parse_docx
from core.video import burn_subtitles

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
OUTPUT_FOLDER = "outputs"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

ALLOWED_DOC_EXTENSIONS = {".xlsx", ".xls", ".docx"}

# In-memory job store  { job_id: { status, message, output_path } }
jobs = {}


@app.errorhandler(HTTPException)
def handle_http_exception(error):
    if request.path.startswith(("/start", "/status", "/download")):
        return jsonify({"error": error.description}), error.code
    return error


@app.errorhandler(Exception)
def handle_exception(error):
    if request.path.startswith(("/start", "/status", "/download")):
        return jsonify({"error": str(error)}), 500
    raise error


def parse_input(file_path: str) -> list[dict]:
    ext = os.path.splitext(file_path)[1].lower()
    if ext in (".xlsx", ".xls"):
        return parse_excel(file_path)
    elif ext == ".docx":
        return parse_docx(file_path)
    else:
        raise ValueError(f"Unsupported file type: {ext}")


def _parse_normalised_position(value: str | None, default: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return min(1.0, max(0.0, parsed))


def _parse_int(value: str | None, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(float(value))
    except (TypeError, ValueError):
        return default
    return min(maximum, max(minimum, parsed))


def _parse_hex_colour(value: str | None, default: str) -> str:
    if not value:
        return default
    value = value.strip()
    if len(value) == 7 and value.startswith("#"):
        try:
            int(value[1:], 16)
            return value
        except ValueError:
            pass
    return default


def run_pipeline(job_id: str, doc_path: str, video_path: str, style_options: dict | None = None):
    """Runs in a background thread. Updates jobs[job_id] as it progresses."""
    try:
        jobs[job_id]["status"] = "parsing"
        jobs[job_id]["message"] = "Parsing translation document…"
        subtitles = parse_input(doc_path)

        if not subtitles:
            raise ValueError("No subtitle entries found in the document.")

        jobs[job_id]["status"] = "generating"
        jobs[job_id]["message"] = f"Generating styled subtitles ({len(subtitles)} entries)…"
        ass_content = generate_ass(subtitles, style_options)

        ass_path = os.path.join(UPLOAD_FOLDER, f"{job_id}.ass")
        with open(ass_path, "w", encoding="utf-8") as f:
            f.write(ass_content)

        jobs[job_id]["status"] = "burning"
        jobs[job_id]["message"] = "Burning subtitles into video (this may take a while)…"
        output_path = os.path.join(OUTPUT_FOLDER, f"{job_id}_final.mp4")
        burn_subtitles(video_path, ass_path, output_path)

        jobs[job_id]["status"] = "done"
        jobs[job_id]["message"] = "Done!"
        jobs[job_id]["output_path"] = output_path
        jobs[job_id]["output_name"] = "localised_" + os.path.basename(video_path)

    except Exception as e:
        jobs[job_id]["status"] = "error"
        jobs[job_id]["message"] = str(e)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/start", methods=["POST"])
def start():
    # Validate translation doc
    if "doc" not in request.files:
        return jsonify({"error": "No translation document uploaded."}), 400

    doc_file = request.files["doc"]
    ext = os.path.splitext(doc_file.filename)[1].lower()
    if ext not in ALLOWED_DOC_EXTENSIONS:
        return jsonify({"error": f"Unsupported document type '{ext}'. Use .docx or .xlsx"}), 400

    # Validate video — either uploaded file or local path
    video_path = None

    if "video" in request.files and request.files["video"].filename:
        video_file = request.files["video"]
        job_id = str(uuid.uuid4())
        video_path = os.path.join(UPLOAD_FOLDER, f"{job_id}_{video_file.filename}")
        video_file.save(video_path)
    elif request.form.get("video_path"):
        video_path = request.form.get("video_path").strip()
        if not os.path.exists(video_path):
            return jsonify({"error": f"Video not found at path: {video_path}"}), 400
        job_id = str(uuid.uuid4())
    else:
        return jsonify({"error": "Provide a video file or a local video path."}), 400

    # Save translation doc
    doc_path = os.path.join(UPLOAD_FOLDER, f"{job_id}_{doc_file.filename}")
    doc_file.save(doc_path)
    style_options = {
        "subtitle_x": _parse_normalised_position(request.form.get("subtitle_x"), 0.5),
        "subtitle_y": _parse_normalised_position(request.form.get("subtitle_y"), 1 - (30 / 1080)),
        "font_family": request.form.get("font_family", "Roche Sans Light").strip(),
        "font_size": _parse_int(request.form.get("font_size"), 50, 24, 96),
        "box_padding_x": _parse_int(request.form.get("box_padding_x"), 0, 0, 40),
        "box_padding_y": _parse_int(request.form.get("box_padding_y"), 0, 0, 40),
        "corner_radius": _parse_int(request.form.get("corner_radius"), 12, 0, 32),
        "box_color": _parse_hex_colour(request.form.get("box_color"), "#000000"),
        "box_opacity": _parse_int(request.form.get("box_opacity"), 90, 0, 100),
    }

    # Register job and kick off background thread
    jobs[job_id] = {"status": "queued", "message": "Queued…", "output_path": None}
    thread = threading.Thread(target=run_pipeline, args=(job_id, doc_path, video_path, style_options), daemon=True)
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/status/<job_id>")
def status(job_id):
    if job_id not in jobs:
        return jsonify({"error": "Unknown job ID"}), 404
    return jsonify(jobs[job_id])


@app.route("/download/<job_id>")
def download(job_id):
    if job_id not in jobs:
        return jsonify({"error": "Unknown job ID"}), 404
    job = jobs[job_id]
    if job["status"] != "done" or not job["output_path"]:
        return jsonify({"error": "Output not ready"}), 400
    return send_file(
        job["output_path"],
        as_attachment=True,
        download_name=job.get("output_name", "output.mp4")
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
