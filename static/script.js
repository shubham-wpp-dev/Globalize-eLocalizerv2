// ── State ─────────────────────────────────────────────────────────
let docFile    = null;
let videoFile  = null;
let activeTab  = 'path';
let pollTimer  = null;
let currentJob = null;
let videoPreviewUrl = null;
const subtitlePosition = { x: 0.5, y: 1 - (30 / 1080) };
const subtitleDragOffset = { x: 0, y: 0 };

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
const subtitleStage = document.getElementById('subtitle-stage');
const subtitlePreviewBox = document.getElementById('subtitle-preview-box');
const subtitleVideoPreview = document.getElementById('subtitle-video-preview');
const positionReadout = document.getElementById('position-readout');
const styleFont = document.getElementById('style-font');
const styleFontSize = document.getElementById('style-font-size');
const styleFontSizeValue = document.getElementById('style-font-size-value');
const styleBoxPaddingX = document.getElementById('style-box-padding-x');
const styleBoxPaddingXValue = document.getElementById('style-box-padding-x-value');
const styleBoxPaddingY = document.getElementById('style-box-padding-y');
const styleBoxPaddingYValue = document.getElementById('style-box-padding-y-value');
const styleCornerRadius = document.getElementById('style-corner-radius');
const styleCornerRadiusValue = document.getElementById('style-corner-radius-value');
const styleBoxColor = document.getElementById('style-box-color');
const styleBoxOpacity = document.getElementById('style-box-opacity');
const styleBoxOpacityValue = document.getElementById('style-box-opacity-value');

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
  setVideoPreview(f);
}
function clearVideo() {
  videoFile = null;
  videoInput.value = '';
  videoSelected.classList.remove('show');
  clearVideoPreview();
}

videoDrop.addEventListener('dragover', e => { e.preventDefault(); videoDrop.classList.add('drag-over'); });
videoDrop.addEventListener('dragleave', () => videoDrop.classList.remove('drag-over'));
videoDrop.addEventListener('drop', e => {
  e.preventDefault(); videoDrop.classList.remove('drag-over');
  const f = e.dataTransfer.files[0];
  if (f) { setVideoFile(f); videoInput.files = e.dataTransfer.files; }
});

function setVideoPreview(file) {
  clearVideoPreview();
  videoPreviewUrl = URL.createObjectURL(file);
  subtitleVideoPreview.src = videoPreviewUrl;
  subtitleStage.classList.add('has-video');
}

function clearVideoPreview() {
  if (videoPreviewUrl) URL.revokeObjectURL(videoPreviewUrl);
  videoPreviewUrl = null;
  subtitleVideoPreview.removeAttribute('src');
  subtitleVideoPreview.load();
  subtitleStage.classList.remove('has-video');
}

function updateSubtitlePreview() {
  const xPercent = subtitlePosition.x * 100;
  const yPercent = subtitlePosition.y * 100;
  const fontSize = Number(styleFontSize.value);
  const paddingX = Number(styleBoxPaddingX.value);
  const paddingY = Number(styleBoxPaddingY.value);
  const cornerRadius = Number(styleCornerRadius.value);
  const opacity = Number(styleBoxOpacity.value) / 100;
  subtitlePreviewBox.style.left = `${xPercent}%`;
  subtitlePreviewBox.style.top = `${yPercent}%`;
  subtitlePreviewBox.style.width = 'fit-content';
  subtitlePreviewBox.style.maxWidth = 'calc(100% - 48px)';
  subtitlePreviewBox.style.padding = `${Math.max(0, paddingY / 3.4)}px ${Math.max(0, paddingX / 3.4)}px`;
  subtitlePreviewBox.style.borderRadius = `${cornerRadius}px`;
  subtitlePreviewBox.style.background = hexToRgba(styleBoxColor.value, opacity);
  subtitlePreviewBox.style.fontFamily = `'${styleFont.value}', sans-serif`;
  subtitlePreviewBox.style.fontSize = `${Math.max(10, fontSize / 3.4)}px`;
  positionReadout.textContent = `x ${Math.round(xPercent)}% / y ${Math.round(yPercent)}%`;
  styleFontSizeValue.textContent = `${fontSize}px`;
  styleBoxPaddingXValue.textContent = `${paddingX}px`;
  styleBoxPaddingYValue.textContent = `${paddingY}px`;
  styleCornerRadiusValue.textContent = `${cornerRadius}px`;
  styleBoxOpacityValue.textContent = `${Math.round(opacity * 100)}%`;
}

function hexToRgba(hex, opacity) {
  const value = hex.replace('#', '');
  const red = parseInt(value.slice(0, 2), 16);
  const green = parseInt(value.slice(2, 4), 16);
  const blue = parseInt(value.slice(4, 6), 16);
  return `rgba(${red}, ${green}, ${blue}, ${opacity})`;
}

function setSubtitlePositionFromPointer(event, offset = subtitleDragOffset) {
  const rect = subtitleStage.getBoundingClientRect();
  const boxRect = subtitlePreviewBox.getBoundingClientRect();
  const minX = (boxRect.width / 2) / rect.width;
  const maxX = 1 - minX;
  const minY = boxRect.height / rect.height;

  const nextX = (event.clientX - offset.x - rect.left) / rect.width;
  const nextY = (event.clientY - offset.y - rect.top) / rect.height;
  subtitlePosition.x = Math.min(maxX, Math.max(minX, nextX));
  subtitlePosition.y = Math.min(1, Math.max(minY, nextY));
  updateSubtitlePreview();
}

subtitlePreviewBox.addEventListener('pointerdown', event => {
  event.preventDefault();
  const boxRect = subtitlePreviewBox.getBoundingClientRect();
  subtitleDragOffset.x = event.clientX - (boxRect.left + boxRect.width / 2);
  subtitleDragOffset.y = event.clientY - boxRect.bottom;
  subtitlePreviewBox.setPointerCapture(event.pointerId);
  setSubtitlePositionFromPointer(event);
});

subtitlePreviewBox.addEventListener('pointermove', event => {
  if (!subtitlePreviewBox.hasPointerCapture(event.pointerId)) return;
  setSubtitlePositionFromPointer(event);
});

subtitlePreviewBox.addEventListener('pointerup', event => {
  if (subtitlePreviewBox.hasPointerCapture(event.pointerId)) {
    subtitlePreviewBox.releasePointerCapture(event.pointerId);
  }
});

subtitleStage.addEventListener('pointerdown', event => {
  if (event.target === subtitlePreviewBox || subtitlePreviewBox.contains(event.target)) return;
  setSubtitlePositionFromPointer(event, { x: 0, y: 0 });
});

[styleFont, styleFontSize, styleBoxPaddingX, styleBoxPaddingY, styleCornerRadius, styleBoxColor, styleBoxOpacity]
  .forEach(input => input.addEventListener('input', updateSubtitlePreview));

updateSubtitlePreview();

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
  fd.append('subtitle_x', subtitlePosition.x.toFixed(4));
  fd.append('subtitle_y', subtitlePosition.y.toFixed(4));
  fd.append('font_family', styleFont.value);
  fd.append('font_size', styleFontSize.value);
  fd.append('box_padding_x', styleBoxPaddingX.value);
  fd.append('box_padding_y', styleBoxPaddingY.value);
  fd.append('corner_radius', styleCornerRadius.value);
  fd.append('box_color', styleBoxColor.value);
  fd.append('box_opacity', styleBoxOpacity.value);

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
