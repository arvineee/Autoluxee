"use strict";
(function () {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  // ---- mobile sidebar -------------------------------------------------------
  const shell = $("[data-shell]");
  if (shell) {
    const openBtn = $("[data-nav-open]");
    const scrim = $("[data-nav-close]");
    const setNav = (open) => {
      shell.classList.toggle("nav-open", open);
      if (scrim) scrim.hidden = !open;
      if (openBtn) openBtn.setAttribute("aria-expanded", String(open));
    };
    if (openBtn) openBtn.addEventListener("click", () => setNav(!shell.classList.contains("nav-open")));
    if (scrim) scrim.addEventListener("click", () => setNav(false));
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") setNav(false); });
  }

  // ---- account menu ---------------------------------------------------------
  const menu = $("[data-menu]");
  if (menu) {
    document.addEventListener("click", (e) => { if (!menu.contains(e.target)) menu.open = false; });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") menu.open = false; });
  }

  // ---- flash messages -------------------------------------------------------
  $$("[data-flash]").forEach((el) => {
    const close = () => el.remove();
    const btn = $("[data-flash-close]", el);
    if (btn) btn.addEventListener("click", close);
    if (el.classList.contains("adm-flash-success")) window.setTimeout(close, 6000);
  });

  // ---- confirm dialogs on forms ---------------------------------------------
  $$("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (!window.confirm(form.dataset.confirm)) e.preventDefault();
    });
  });

  // ---- auto-submit selects --------------------------------------------------
  $$("select[data-autosubmit]").forEach((sel) => sel.addEventListener("change", () => sel.form && sel.form.submit()));

  // ---- show / hide password -------------------------------------------------
  $$("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = document.getElementById(btn.dataset.togglePassword);
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-pressed", String(show));
      btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
      const use = $("use", btn);
      if (use) use.setAttribute("href", show ? "#i-eye-off" : "#i-eye");
    });
  });

  // ---- password strength hint ----------------------------------------------
  const strengthInput = $("[data-strength-input]");
  const meter = $("[data-strength]");
  if (strengthInput && meter) {
    const label = $("[data-strength-label]", meter);
    const names = ["", "Too short", "Fair", "Good", "Strong"];
    strengthInput.addEventListener("input", () => {
      const v = strengthInput.value;
      meter.hidden = v.length === 0;
      let score = 0;
      if (v.length >= 12) score++;
      if (v.length >= 16) score++;
      if (/[a-z]/.test(v) && /[A-Z0-9]/.test(v)) score++;
      if (/[^A-Za-z0-9]/.test(v) || v.length >= 22) score++;
      if (v.length < 12) score = Math.min(score, 1) || 1;
      meter.dataset.level = String(Math.max(score, 1));
      if (label) label.textContent = names[Math.max(score, 1)];
    });
  }

  // ---- products list: select all + bulk bar ---------------------------------
  const bulk = $("[data-bulk]");
  if (bulk) {
    const checks = $$("[data-row-check]");
    const all = $("[data-select-all]");
    const count = $("[data-bulk-count]", bulk);
    const refresh = () => {
      const n = checks.filter((c) => c.checked).length;
      bulk.hidden = n === 0;
      if (count) count.textContent = String(n);
      if (all) { all.checked = n > 0 && n === checks.length; all.indeterminate = n > 0 && n < checks.length; }
    };
    checks.forEach((c) => c.addEventListener("change", refresh));
    if (all) all.addEventListener("change", () => { checks.forEach((c) => { c.checked = all.checked; }); refresh(); });
    bulk.addEventListener("submit", (e) => {
      const action = bulk.elements.action.value;
      if (!action) { e.preventDefault(); bulk.elements.action.focus(); return; }
      if (action === "delete" && !window.confirm("Permanently delete the selected products and their photos?")) e.preventDefault();
    });
  }

  // ---- product editor -------------------------------------------------------
  const form = $("[data-product-form]");
  if (form) {
    const counter = document.getElementById("description-count");
    const desc = $("[data-counter]", form);
    if (desc && counter) desc.addEventListener("input", () => { counter.textContent = String(desc.value.length); });

    const drop = $("[data-drop]");
    const input = drop && $("input[type=file]", drop);
    const previews = $("[data-previews]");
    const hint = $("[data-upload-hint]");
    const maxBytes = drop ? Number(drop.dataset.maxBytes || 0) : 0;
    const fmt = (b) => (b >= 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1024)) + " KB");
    const render = () => {
      if (!input || !previews) return;
      previews.innerHTML = "";
      let total = 0;
      Array.from(input.files).forEach((file) => {
        total += file.size;
        const li = document.createElement("li");
        const img = document.createElement("img");
        img.alt = "";
        img.src = URL.createObjectURL(file);
        img.onload = () => URL.revokeObjectURL(img.src);
        const cap = document.createElement("span");
        cap.textContent = fmt(file.size);
        li.append(img, cap);
        previews.append(li);
      });
      if (hint) {
        const n = input.files.length;
        const tooBig = maxBytes && total > maxBytes * 0.95;
        hint.textContent = n ? `${n} new photo${n === 1 ? "" : "s"} · ${fmt(total)}${tooBig ? ". That is more than the server accepts in one save; add fewer photos at a time." : ". They upload when you save."}` : "";
        hint.style.color = tooBig ? "var(--red)" : "";
      }
    };
    if (input) input.addEventListener("change", render);
    if (drop && input) {
      ["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("is-over"); }));
      ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove("is-over"); }));
      drop.addEventListener("drop", (e) => {
        if (e.dataTransfer && e.dataTransfer.files.length) { input.files = e.dataTransfer.files; render(); }
      });
    }
    form.addEventListener("submit", () => {
      const btn = $("[data-save-btn]");
      if (btn) { btn.disabled = true; btn.textContent = "Saving…"; }
    });
  }

  // ---- sign-in forms: prevent double submit ---------------------------------
  $$("[data-auth-form]").forEach((f) => f.addEventListener("submit", () => {
    const btn = $("button[type=submit]", f);
    if (btn) window.setTimeout(() => { btn.disabled = true; }, 0);
  }));
})();
