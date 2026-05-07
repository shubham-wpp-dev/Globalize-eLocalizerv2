// ── State ─────────────────────────────────────────────────────────
let docFile    = null;
let videoFile  = null;
let activeTab  = 'path';
let pollTimer  = null;
let currentJob = null;

// ── Elements ──────────────────────────────────────────────────────
const docInput      = document.getElementById('doc-input');
const docSelected   = document.getElementById('doc-selected');
const docName       = document.getElementById('doc-name');
const docClear      = document.getElementById('doc-clear');
const docDrop       = document.getElementById('doc-drop');

const videoInput    = document.getElementById('video-input');
const videoSelected = document.getElementById('video-selected');
const videoName     = document.getElementById('video-name');
const videoClear    = document.getElementById('video-clear');
const videoDrop     = document.getElementById('video-drop');
const videoPathInput= document.getElementById('video-path-input');

const btnStart      = document.getElementById('btn-start');
const progressPanel = document.getElementById('progress-panel');
const progressLabel = document.getElementById('progress-label');
const errorPanel    = document.getElementById('error-panel');
const downloadPanel = document.getElementById('download-panel');
const btnDownload   = document.getElementById('btn-download');
const doneSub       = document.getElementById('done-sub');
const footerStatus  = document.getElementById('footer-status');

const steps = {
  parsing:    document.getElementById('step-parsing'),
  generating: document.getElementById('step-generating'),
  burning:    document.getElementById('step-burning'),
};

// ── Video tabs ────────────────────────────────────────────────────
document.querySelectorAll('.vtab').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.vtab').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.video-panel').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    activeTab = btn.dataset.tab;
    document.getElementById(`panel-${activeTab}`).classList.add('active');
  });
});

// ── Doc file ──────────────────────────────────────────────────────
docInput.addEventListener('change', () => setDocFile(docInput.files[0]));
docClear.addEventListener('click', (e) => { e.stopPropagation(); clearDoc(); });

function setDocFile(f) {
  if (!f) return;
  docFile = f;
  docName.textContent = f.name;
  docSelected.classList.add('show');
}
function clearDoc() {
  docFile = null;
  docInput.value = '';
  docSelected.classList.remove('show');
}

// Drag-and-drop for doc
docDrop.addEventListener('dragover', e => { e.preventDefault(); docDrop.classList.add('drag-over'); });
docDrop.addEventListener('dragleave', () => docDrop.classList.remove('drag-over'));
docDrop.addEventListener('drop', e => {
  e.preventDefault(); docDrop.classList.remove('drag-over');
  const f = e.dataTransfer.files[0];
  if (f) { setDocFile(f); docInput.files = e.dataTransfer.files; }
});

// ── Video file ────────────────────────────────────────────────────
videoInput.addEventListener('change', () => setVideoFile(videoInput.files[0]));
videoClear.addEventListener('click', (e) => { e.stopPropagation(); clearVideo(); });

function setVideoFile(f) {
  if (!f) return;
  videoFile = f;
  videoName.textContent = f.name;
  videoSelected.classList.add('show');
}
function clearVideo() {
  videoFile = null;
  videoInput.value = '';
  videoSelected.classList.remove('show');
}

videoDrop.addEventListener('dragover', e => { e.preventDefault(); videoDrop.classList.add('drag-over'); });
videoDrop.addEventListener('dragleave', () => videoDrop.classList.remove('drag-over'));
videoDrop.addEventListener('drop', e => {
  e.preventDefault(); videoDrop.classList.remove('drag-over');
  const f = e.dataTransfer.files[0];
  if (f) { setVideoFile(f); videoInput.files = e.dataTransfer.files; }
});

// ── Submit ────────────────────────────────────────────────────────
btnStart.addEventListener('click', startJob);

async function startJob() {
  // Validate
  if (!docFile) { showError('Please upload a translation document (.docx or .xlsx).'); return; }
  if (activeTab === 'path' && !videoPathInput.value.trim()) {
    showError('Please enter the video file path.'); return;
  }
  if (activeTab === 'upload' && !videoFile) {
    showError('Please select a video file to upload.'); return;
  }

  // Build form data
  const fd = new FormData();
  fd.append('doc', docFile);
  if (activeTab === 'upload') {
    fd.append('video', videoFile);
  } else {
    fd.append('video_path', videoPathInput.value.trim());
  }

  resetUI();
  showProgress();
  btnStart.disabled = true;

  try {
    const res = await fetch('/start', { method: 'POST', body: fd });
    const data = await parseApiResponse(res);
    if (!res.ok || data.error) { showError(data.error || 'Server error.'); resetBtn(); return; }
    currentJob = data.job_id;
    footerStatus.textContent = `job: ${currentJob.slice(0,8)}…`;
    pollStatus();
  } catch (e) {
    showError('Could not reach server: ' + e.message);
    resetBtn();
  }
}

// ── Polling ───────────────────────────────────────────────────────
function pollStatus() {
  pollTimer = setTimeout(async () => {
    try {
      const res  = await fetch(`/status/${currentJob}`);
      const data = await parseApiResponse(res);
      if (!res.ok || data.error) {
        showError(data.error || 'Server error.');
        resetBtn();
        return;
      }
      applyStatus(data);
      if (data.status !== 'done' && data.status !== 'error') {
        pollStatus();
      }
    } catch (e) {
      showError('Lost connection to server.');
      resetBtn();
    }
  }, 1200);
}

async function parseApiResponse(res) {
  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return res.json();
  }

  const text = await res.text();
  const title = text.match(/<title>(.*?)<\/title>/i)?.[1]?.trim();
  const heading = text.match(/<h1[^>]*>(.*?)<\/h1>/i)?.[1]?.replace(/<[^>]+>/g, '').trim();
  const detail = title || heading || text.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  return {
    error: detail
      ? `Server returned ${res.status} ${res.statusText}: ${detail}`
      : `Server returned ${res.status} ${res.statusText}.`
  };
}

const STATUS_STEP = {
  queued:     null,
  parsing:    'parsing',
  generating: 'generating',
  burning:    'burning',
};

function applyStatus(data) {
  progressLabel.textContent = data.message || '…';
  footerStatus.textContent  = data.status;

  // Activate steps
  const order = ['parsing', 'generating', 'burning'];
  const active = STATUS_STEP[data.status];
  const activeIdx = order.indexOf(active);

  order.forEach((key, i) => {
    steps[key].classList.remove('active', 'done');
    if (i < activeIdx) steps[key].classList.add('done');
    else if (i === activeIdx) steps[key].classList.add('active');
  });

  if (data.status === 'done') {
    order.forEach(k => { steps[k].classList.remove('active'); steps[k].classList.add('done'); });
    showDone();
  }
  if (data.status === 'error') {
    showError(data.message);
    resetBtn();
  }
}

// ── UI helpers ────────────────────────────────────────────────────
function showProgress() {
  progressPanel.classList.add('show');
  errorPanel.classList.remove('show');
  downloadPanel.classList.remove('show');
}

function showDone() {
  progressPanel.classList.remove('show');
  downloadPanel.classList.add('show');
  btnDownload.href = `/download/${currentJob}`;
  doneSub.textContent = `localised_${docFile ? docFile.name.split('.')[0] : 'output'}.mp4 is ready`;
  btnStart.disabled = false;
  footerStatus.textContent = 'done ✓';
}

function showError(msg) {
  errorPanel.textContent = '⚠  ' + msg;
  errorPanel.classList.add('show');
  progressPanel.classList.remove('show');
  footerStatus.textContent = 'error';
}

function resetUI() {
  errorPanel.classList.remove('show');
  downloadPanel.classList.remove('show');
  progressPanel.classList.remove('show');
  Object.values(steps).forEach(el => el.classList.remove('active', 'done'));
}

function resetBtn() {
  btnStart.disabled = false;
}

// Cleanup poll on unload
window.addEventListener('beforeunload', () => clearTimeout(pollTimer));
