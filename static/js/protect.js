/**
 * Блокировка копирования, контекстного меню и drag-n-drop в защищённых блоках.
 * Активируется на любых элементах с классом .protected.
 *
 * Не запрещает обычные действия за пределами этих блоков —
 * скачивание разрешено только через специальный <a class="downloadable"> или
 * штатную кнопку «Скачать материалы».
 */
(function () {
  function isInProtected(el) {
    return el && el.closest && el.closest(".protected");
  }

  ["copy", "cut", "contextmenu", "selectstart", "dragstart"].forEach((ev) => {
    document.addEventListener(ev, (e) => {
      if (isInProtected(e.target) && !(e.target.closest && e.target.closest(".downloadable"))) {
        e.preventDefault();
        e.stopPropagation();
      }
    }, true);
  });

  // блокируем стандартные горячие клавиши «сохранить как / печать» внутри protected
  document.addEventListener("keydown", (e) => {
    const t = e.target;
    if (!isInProtected(t)) return;
    const k = (e.key || "").toLowerCase();
    if (e.ctrlKey || e.metaKey) {
      if (k === "s" || k === "p" || k === "c" || k === "x") {
        e.preventDefault();
      }
    }
  }, true);
})();
