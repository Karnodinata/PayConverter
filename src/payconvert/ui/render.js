/* Modul Perender DOM Aman PayConvert (murni createElement & textContent) */

(function () {
  "use strict";

  const MODE_CTA = {
    convert: "CONVERT!",
    merge_pdf: "GABUNG PDF!",
    split_pdf: "PECAH PDF!",
    compress_pdf: "KOMPRES PDF!",
  };

  function createIconButton(symbol, titleText, busyChecker, onClick) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn-icon";
    btn.textContent = symbol;
    btn.title = titleText;
    btn.addEventListener("click", () => {
      if (!busyChecker()) onClick();
    });
    return btn;
  }

  function renderFileList(el, state, callbacks) {
    el.fileList.replaceChildren();
    state.files.forEach((file, idx) => {
      const li = document.createElement("li");
      li.className = "file-row";
      if (file.outcomeState === "ok") li.classList.add("status-ok");
      if (file.outcomeState === "err") li.classList.add("status-err");

      const main = document.createElement("div");
      main.className = "file-main";

      const title = document.createElement("p");
      title.className = "file-name";
      title.textContent = `${idx + 1}. ${file.name}`;

      const sub = document.createElement("p");
      sub.className = "file-sub";
      const baseMeta = `${file.category} • ${file.size_label}`;
      sub.textContent = file.status ? `${baseMeta} | ${file.status}` : baseMeta;
      main.append(title, sub);

      const controls = document.createElement("div");
      controls.className = "file-controls";

      const tag = document.createElement("span");
      tag.className = "ext-tag";
      tag.textContent = `.${file.ext.toUpperCase()}`;
      controls.appendChild(tag);

      const isBusy = () => state.busy;
      if (state.mode === "merge_pdf" && state.files.length > 1) {
        controls.append(
          createIconButton("^", "Naikkan urutan", isBusy, () => callbacks.onMove(idx, -1)),
          createIconButton("v", "Turunkan urutan", isBusy, () => callbacks.onMove(idx, 1))
        );
      }
      controls.appendChild(
        createIconButton("X", "Hapus file", isBusy, () => callbacks.onRemove(idx))
      );

      li.append(main, controls);
      el.fileList.appendChild(li);
    });
  }

  function renderFormatChips(el, state, onSelectFormat) {
    el.formatChips.replaceChildren();
    if (state.files.length === 0) {
      const note = document.createElement("span");
      note.className = "placeholder-note";
      note.textContent = "Pilih file dulu untuk melihat format tujuan.";
      el.formatChips.appendChild(note);
      return;
    }

    if (state.availableTargets.length === 0) {
      const warn = document.createElement("span");
      warn.className = "placeholder-note";
      warn.textContent = "Kombinasi file berbeda kategori — pilih jenis file sejenis.";
      el.formatChips.appendChild(warn);
      return;
    }

    state.availableTargets.forEach((fmt) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "chip-btn";
      if (fmt === state.selectedTarget) chip.classList.add("selected");
      chip.textContent = fmt.toUpperCase();
      chip.addEventListener("click", () => {
        if (!state.busy) onSelectFormat(fmt);
      });
      el.formatChips.appendChild(chip);
    });
  }

  function renderFolderInfo(el, state) {
    el.outputDirLabel.textContent = state.outputDir || "Sama dengan folder file asal";
    el.btnResetFolder.classList.toggle("hidden", !state.outputDir);
  }

  function renderControlsState(el, state, canExecuteFn) {
    el.btnConvert.textContent = state.busy ? "MEMPROSES..." : MODE_CTA[state.mode];
    el.btnConvert.disabled = !canExecuteFn();
  }

  window.PayConvertRenderer = {
    renderFileList,
    renderFormatChips,
    renderFolderInfo,
    renderControlsState,
  };
})();
