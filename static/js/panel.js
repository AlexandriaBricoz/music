/**
 * panel.js — общий JS для кастомной админ-панели.
 *
 * Сейчас:
 *   - перехватывает клик по любой кнопке с data-delete-url,
 *     показывает модалку подтверждения и при «Удалить» отправляет
 *     POST на этот URL с CSRF-токеном.
 *
 * Будущее: подключение модалок «Добавление урока/звука/отзыва/вопроса»
 * прямо со страниц списков (Figma «Personal info»).
 */

(function () {
  "use strict";

  function getCsrf() {
    const m = document.cookie.match(/csrftoken=([^;]+)/);
    if (m) return decodeURIComponent(m[1]);
    const el = document.querySelector("input[name=csrfmiddlewaretoken]");
    return el ? el.value : "";
  }

  function buildModal(message, onConfirm) {
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay is-open";
    overlay.innerHTML = `
      <div class="modal modal--sm" role="dialog" aria-modal="true">
        <div class="modal__header">
          <h3 class="modal__title">Подтвердите действие</h3>
          <button type="button" class="modal__close" aria-label="Закрыть">×</button>
        </div>
        <div class="modal__body">
          <p style="margin: 0; color: var(--color-ink); font-size: var(--fs-16);"></p>
        </div>
        <div class="modal__footer">
          <button type="button" class="btn btn--ghost" data-action="cancel">Отмена</button>
          <button type="button" class="btn btn--danger" data-action="confirm">Удалить</button>
        </div>
      </div>
    `;
    overlay.querySelector("p").textContent = message;
    document.body.appendChild(overlay);

    function close() {
      overlay.remove();
      document.removeEventListener("keydown", onKey);
    }
    function onKey(e) { if (e.key === "Escape") close(); }
    document.addEventListener("keydown", onKey);

    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) close();
    });
    overlay.querySelector(".modal__close").addEventListener("click", close);
    overlay.querySelector("[data-action='cancel']").addEventListener("click", close);
    overlay.querySelector("[data-action='confirm']").addEventListener("click", () => {
      onConfirm();
      close();
    });
  }

  function sendDelete(url) {
    const form = document.createElement("form");
    form.method = "POST";
    form.action = url;
    form.style.display = "none";

    const csrf = document.createElement("input");
    csrf.type = "hidden";
    csrf.name = "csrfmiddlewaretoken";
    csrf.value = getCsrf();
    form.appendChild(csrf);

    document.body.appendChild(form);
    form.submit();
  }

  document.addEventListener("click", function (e) {
    const btn = e.target.closest("[data-delete-url]");
    if (!btn) return;
    e.preventDefault();
    const url = btn.dataset.deleteUrl;
    const msg = btn.dataset.deleteConfirm || "Удалить безвозвратно?";
    buildModal(msg, () => sendDelete(url));
  });
})();

/* ================= Красивый file-input: подсказка с именем + drag & drop ================= */
(function () {
  function fmt(n) {
    if (n < 1024) return n + " Б";
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " КБ";
    if (n < 1024 * 1024 * 1024) return (n / (1024 * 1024)).toFixed(1) + " МБ";
    return (n / (1024 * 1024 * 1024)).toFixed(2) + " ГБ";
  }

  document.querySelectorAll("[data-file-field]").forEach((field) => {
    if (field.dataset.init) return;
    field.dataset.init = "1";
    const input = field.querySelector('input[type="file"]');
    const drop = field.querySelector(".file-field__drop");
    const hint = field.querySelector("[data-file-hint]");
    if (!input || !drop || !hint) return;
    const hintDefault = hint.textContent;

    function reflect() {
      const f = input.files && input.files[0];
      if (f) {
        hint.textContent = f.name + " · " + fmt(f.size);
        drop.classList.add("is-picked");
      } else {
        hint.textContent = hintDefault;
        drop.classList.remove("is-picked");
      }
    }
    input.addEventListener("change", reflect);
    reflect();

    // Drag & drop
    ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => {
      e.preventDefault(); e.stopPropagation();
      drop.classList.add("is-drag");
    }));
    ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => {
      e.preventDefault(); e.stopPropagation();
      drop.classList.remove("is-drag");
    }));
    drop.addEventListener("drop", (e) => {
      const files = e.dataTransfer && e.dataTransfer.files;
      if (files && files.length) {
        input.files = files;
        reflect();
      }
    });
  });
})();

/* ================= Дерево уроков (Курс → Глава → Уроки) ================= */
(function () {
  document.querySelectorAll(".lesson-tree").forEach((tree) => {
    if (tree.dataset.init) return;
    tree.dataset.init = "1";

    const search = tree.querySelector(".lesson-tree__search");
    const counter = tree.querySelector("[data-counter]");
    const clearBtn = tree.querySelector(".lesson-tree__clear");
    const collapseBtn = tree.querySelector(".lesson-tree__collapse");
    const expandBtn = tree.querySelector(".lesson-tree__expand");

    const allBoxes = () => Array.from(tree.querySelectorAll('input[type="checkbox"]'));
    const allLessons = () => Array.from(tree.querySelectorAll(".tree-lesson"));

    function updateCounters() {
      // Общий счётчик
      const selectedBoxes = allBoxes().filter((cb) => cb.checked);
      if (counter) counter.textContent = String(selectedBoxes.length);
      // Плашки на главах и курсах
      tree.querySelectorAll("[data-chapter-badge]").forEach((badge) => {
        const chId = badge.dataset.chapterBadge;
        const items = tree.querySelectorAll('input[data-chapter-id="' + chId + '"]');
        const sel = Array.from(items).filter((i) => i.checked).length;
        badge.textContent = sel + "/" + items.length;
      });
      tree.querySelectorAll("[data-course-badge]").forEach((badge) => {
        const cId = badge.dataset.courseBadge;
        const items = tree.querySelectorAll('input[data-course-id="' + cId + '"]');
        const sel = Array.from(items).filter((i) => i.checked).length;
        badge.textContent = sel + "/" + items.length;
      });
    }

    function filter() {
      const q = (search.value || "").trim().toLowerCase();
      // Показываем/скрываем уроки
      allLessons().forEach((lesson) => {
        const t = (lesson.dataset.title || "") + " " + lesson.textContent.toLowerCase();
        lesson.hidden = q && !t.includes(q);
      });
      // Скрываем главы/курсы без видимых уроков
      tree.querySelectorAll(".tree-chapter").forEach((ch) => {
        const anyVisible = Array.from(ch.querySelectorAll(".tree-lesson"))
          .some((l) => !l.hidden);
        ch.hidden = !anyVisible;
        if (q && anyVisible) ch.open = true;
      });
      tree.querySelectorAll(".tree-course").forEach((c) => {
        const anyVisible = Array.from(c.querySelectorAll(".tree-chapter"))
          .some((ch) => !ch.hidden);
        c.hidden = !anyVisible;
        if (q && anyVisible) c.open = true;
      });
    }

    // Групповые кнопки в саммари
    tree.addEventListener("click", (e) => {
      const t = e.target.closest("[data-select-course],[data-deselect-course],[data-select-chapter]");
      if (!t) return;
      e.preventDefault();
      e.stopPropagation();
      let selector, checked;
      if (t.dataset.selectCourse) {
        selector = 'input[data-course-id="' + t.dataset.selectCourse + '"]';
        checked = true;
      } else if (t.dataset.deselectCourse) {
        selector = 'input[data-course-id="' + t.dataset.deselectCourse + '"]';
        checked = false;
      } else if (t.dataset.selectChapter) {
        selector = 'input[data-chapter-id="' + t.dataset.selectChapter + '"]';
        // toggle: если все выбраны — снять, иначе выбрать все
        const items = tree.querySelectorAll(selector);
        const allSel = Array.from(items).every((i) => i.checked);
        checked = !allSel;
      }
      tree.querySelectorAll(selector).forEach((cb) => { cb.checked = checked; });
      updateCounters();
    });

    // Клик по саммари главы/курса не должен реагировать на клики по кнопкам
    tree.querySelectorAll("summary .tree-btn").forEach((btn) => {
      btn.addEventListener("click", (e) => e.preventDefault());
    });

    if (search) search.addEventListener("input", filter);
    if (clearBtn) clearBtn.addEventListener("click", () => {
      allBoxes().forEach((cb) => { cb.checked = false; });
      updateCounters();
    });
    if (collapseBtn) collapseBtn.addEventListener("click", () => {
      tree.querySelectorAll("details").forEach((d) => { d.open = false; });
    });
    if (expandBtn) expandBtn.addEventListener("click", () => {
      tree.querySelectorAll("details").forEach((d) => { d.open = true; });
    });
    tree.addEventListener("change", updateCounters);
    updateCounters();
  });
})();
