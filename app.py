import os
import uuid
import threading
from flask import Flask, request, jsonify, send_file, render_template # type: ignore
from werkzeug.exceptions import HTTPException
from core.subtitles import generate_srt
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


def run_pipeline(job_id: str, doc_path: str, video_path: str):
    """Runs in a background thread. Updates jobs[job_id] as it progresses."""
    try:
        jobs[job_id]["status"] = "parsing"
        jobs[job_id]["message"] = "Parsing translation document…"
        subtitles = parse_input(doc_path)

        if not subtitles:
            raise ValueError("No subtitle entries found in the document.")

        jobs[job_id]["status"] = "generating"
        jobs[job_id]["message"] = f"Generating SRT ({len(subtitles)} entries)…"
        srt_content = generate_srt(subtitles)

        srt_path = os.path.join(UPLOAD_FOLDER, f"{job_id}.srt")
        with open(srt_path, "w", encoding="utf-8") as f:
            f.write(srt_content)

        jobs[job_id]["status"] = "burning"
        jobs[job_id]["message"] = "Burning subtitles into video (this may take a while)…"
        output_path = os.path.join(OUTPUT_FOLDER, f"{job_id}_final.mp4")
        burn_subtitles(video_path, srt_path, output_path)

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

    # Register job and kick off background thread
    jobs[job_id] = {"status": "queued", "message": "Queued…", "output_path": None}
    thread = threading.Thread(target=run_pipeline, args=(job_id, doc_path, video_path), daemon=True)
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
