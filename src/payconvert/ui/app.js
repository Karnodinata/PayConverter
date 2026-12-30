/* Pengendali State & Aksi Antarmuka PayConvert */

(function () {
  "use strict";

  const renderer = window.PayConvertRenderer;

  const MODE_HINTS = {
    convert: "PDF • DOCX • DOC • XLSX • CSV • PPTX • TXT • MD • HTML • JSON • PNG/JPG",
    merge_pdf: "PILIH MINIMAL 2 FILE PDF ATAU GAMBAR UNTUK DIGABUNG JADI 1 PDF",
    split_pdf: "PILIH FILE PDF UNTUK DIEKSTRAK ATAU DIPECAH PER HALAMAN",
    compress_pdf: "PILIH FILE PDF UNTUK DIPERKECIL UKURANNYA SECARA OFFLINE",
  };

  const state = {
    mode: "convert",
    files: [],
    availableTargets: [],
    selectedTarget: "",
    outputDir: "",
    lastResultFolder: "",
    busy: false,
  };

  const el = {
    dropzone: document.getElementById("dropzone"),
    emptyState: document.getElementById("empty-state"),
    listState: document.getElementById("list-state"),
    modeHint: document.getElementById("mode-hint"),
    fileCounter: document.getElementById("file-counter"),
    fileList: document.getElementById("file-list"),
    rowTargetFormat: document.getElementById("row-target-format"),
    rowPageRange: document.getElementById("row-page-range"),
    inputPageRange: document.getElementById("input-page-range"),
    formatChips: document.getElementById("format-chips"),
    outputDirLabel: document.getElementById("output-dir-label"),
    btnPickEmpty: document.getElementById("btn-pick-empty"),
    btnAddMore: document.getElementById("btn-add-more"),
    btnClearAll: document.getElementById("btn-clear-all"),
    btnPickFolder: document.getElementById("btn-pick-folder"),
    btnResetFolder: document.getElementById("btn-reset-folder"),
    btnOpenOutput: document.getElementById("btn-open-output"),
    btnConvert: document.getElementById("btn-convert"),
    progressFill: document.getElementById("progress-fill"),
    statusText: document.getElementById("status-text"),
    modeBtns: Array.from(document.querySelectorAll(".mode-btn")),
  };

  function getApi() {
    return window.pywebview && window.pywebview.api ? window.pywebview.api : null;
  }

  function waitForApi() {
    const ready = getApi();
    if (ready) return Promise.resolve(ready);
    return new Promise((resolve) => {
      const onReady = () => resolve(getApi());
      window.addEventListener("pywebviewready", onReady, { once: true });
      setTimeout(() => resolve(getApi()), 1500);
    });
  }

  function canExecute() {
    if (state.busy || state.files.length === 0) return false;
    if (state.mode === "convert") {
      return Boolean(state.selectedTarget) && state.files.every((f) => f.supported);
    }
    if (state.mode === "merge_pdf") return state.files.length >= 2;
    return state.files.every((f) => f.ext === "pdf");
  }

  function setStatus(message, percent) {
    el.statusText.textContent = message;
    el.progressFill.style.width = `${Math.max(0, Math.min(100, percent))}%`;
  }

  function renderAll() {
    const hasFiles = state.files.length > 0;
    el.emptyState.classList.toggle("hidden", hasFiles);
    el.listState.classList.toggle("hidden", !hasFiles);
    el.fileCounter.textContent = `${state.files.length} FILE DIPILIH`;

    renderer.renderFileList(el, state, {
      onMove: moveFile,
      onRemove: removeFile,
    });
    renderer.renderFormatChips(el, state, (fmt) => {
      state.selectedTarget = fmt;
      renderAll();
    });
    renderer.renderFolderInfo(el, state);
    renderer.renderControlsState(el, state, canExecute);
  }

  async function refreshTargetsAndRender() {
    const api = getApi();
    const validExts = state.files.filter((f) => f.supported).map((f) => f.ext);
    state.availableTargets =
      api && validExts.length > 0 ? await api.get_target_options(validExts) : [];
    if (!state.availableTargets.includes(state.selectedTarget)) {
      state.selectedTarget = state.availableTargets[0] || "";
    }
    renderAll();
  }

  function addFilesToState(newItems) {
    const existing = new Set(state.files.map((item) => item.path));
    for (const item of newItems) {
      if (!existing.has(item.path)) {
        state.files.push({ ...item, status: "", outcomeState: "" });
        existing.add(item.path);
      }
    }
    refreshTargetsAndRender();
  }

  function moveFile(index, delta) {
    const targetIdx = index + delta;
    if (targetIdx < 0 || targetIdx >= state.files.length) return;
    const tmp = state.files[index];
    state.files[index] = state.files[targetIdx];
    state.files[targetIdx] = tmp;
    renderAll();
  }

  function removeFile(index) {
    state.files.splice(index, 1);
    refreshTargetsAndRender();
  }

  function clearFiles() {
    if (state.busy) return;
    state.files = [];
    state.availableTargets = [];
    state.selectedTarget = "";
    state.lastResultFolder = "";
    el.btnOpenOutput.classList.add("hidden");
    setStatus("DAFTAR FILE DIBERSIHKAN.", 0);
    renderAll();
  }

  function setMode(nextMode) {
    if (state.busy) return;
    state.mode = nextMode;
    el.modeBtns.forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.mode === nextMode);
    });
    el.modeHint.textContent = MODE_HINTS[nextMode] || MODE_HINTS.convert;
    el.rowTargetFormat.classList.toggle("hidden", nextMode !== "convert");
    el.rowPageRange.classList.toggle("hidden", nextMode !== "split_pdf");
    renderAll();
  }

  async function handlePickFiles() {
    if (state.busy) return;
    const api = await waitForApi();
    if (!api) {
      setStatus("JEMBATAN DESKTOP BELUM SIAP, COBA KLIK LAGI.", 0);
      return;
    }
    try {
      const picked = await api.pick_files();
      if (Array.isArray(picked) && picked.length > 0) {
        addFilesToState(picked);
        setStatus(`+${picked.length} FILE DITAMBAHKAN.`, 0);
      }
    } catch (err) {
      setStatus(`GAGAL BUKA DIALOG FILE: ${String(err)}`, 0);
    }
  }

  async function handlePickFolder() {
    if (state.busy) return;
    const api = await waitForApi();
    if (!api) return;
    try {
      const folder = await api.pick_output_folder();
      if (folder) {
        state.outputDir = folder;
        renderer.renderFolderInfo(el, state);
      }
    } catch (err) {
      setStatus(`GAGAL BUKA DIALOG FOLDER: ${String(err)}`, 0);
    }
  }

  function applyBatchSummary(summary) {
    if (!summary) return;
    const byPath = new Map((summary.outcomes || []).map((o) => [o.source_path, o]));
    if (state.mode === "merge_pdf" && summary.outcomes && summary.outcomes[0]) {
      const first = summary.outcomes[0];
      state.files.forEach((f) => {
        f.status = first.message;
        f.outcomeState = first.success ? "ok" : "err";
      });
    } else {
      state.files.forEach((f) => {
        const hit = byPath.get(f.path);
        if (hit) {
          f.status = hit.message;
          f.outcomeState = hit.success ? "ok" : "err";
        }
      });
    }

    if (summary.output_folder) {
      state.lastResultFolder = summary.output_folder;
      el.btnOpenOutput.classList.remove("hidden");
    }
    setStatus(`SELESAI: ${summary.succeeded} BERHASIL, ${summary.failed} GAGAL.`, 100);
    renderAll();
  }

  async function handleStartConversion() {
    const api = getApi();
    if (!api || !canExecute()) return;
    state.busy = true;
    el.btnOpenOutput.classList.add("hidden");
    renderer.renderControlsState(el, state, canExecute);
    setStatus("MEMULAI PROSES...", 8);

    try {
      const summary = await api.start_conversion({
        input_paths: state.files.map((f) => f.path),
        target_format: state.selectedTarget,
        output_dir: state.outputDir || null,
        mode: state.mode,
        page_range: el.inputPageRange.value || "",
      });
      applyBatchSummary(summary);
    } catch (err) {
      setStatus(`KESALAHAN: ${String(err)}`, 0);
    } finally {
      state.busy = false;
      renderer.renderControlsState(el, state, canExecute);
    }
  }

  window.__onNativeFilesDropped = function (items) {
    el.dropzone.classList.remove("drag-active");
    if (Array.isArray(items) && items.length > 0 && !state.busy) {
      addFilesToState(items);
      setStatus(`+${items.length} FILE MASUK.`, 0);
    }
  };

  window.__onConvertProgress = function (packet) {
    if (!packet) return;
    const pct = packet.total > 0 ? Math.round((packet.current / packet.total) * 90) : 50;
    setStatus(`[${packet.current}/${packet.total}] ${packet.label}`, pct);
  };

  el.btnPickEmpty.addEventListener("click", handlePickFiles);
  el.btnAddMore.addEventListener("click", handlePickFiles);
  el.btnClearAll.addEventListener("click", clearFiles);
  el.btnPickFolder.addEventListener("click", handlePickFolder);
  el.btnResetFolder.addEventListener("click", () => {
    if (!state.busy) {
      state.outputDir = "";
      renderer.renderFolderInfo(el, state);
    }
  });
  el.btnOpenOutput.addEventListener("click", () => {
    const api = getApi();
    const target = state.lastResultFolder || state.outputDir;
    if (api && target) api.open_folder(target);
  });
  el.btnConvert.addEventListener("click", handleStartConversion);
  el.modeBtns.forEach((btn) => {
    btn.addEventListener("click", () => setMode(btn.dataset.mode));
  });

  document.addEventListener("dragenter", () => el.dropzone.classList.add("drag-active"));
  document.addEventListener("dragleave", (ev) => {
    if (ev.relatedTarget === null) el.dropzone.classList.remove("drag-active");
  });
  document.addEventListener("drop", () => el.dropzone.classList.remove("drag-active"));
})();
