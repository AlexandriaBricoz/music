/**
 * Интерактивный круг «Матрицы Музыки Белецкого».
 *
 * Стиль выровнен по Figma-мандале (node 116:241): нейтральные серые
 * сектора с тонким white-stroke, off-white центр с золотым знаком,
 * подпись «Белецкого» каллиграфией.
 *
 * Структура (N секторов = N слогов):
 *   ┌── тонкая внешняя окружность + один штрих на сектор
 *   ├── 0–4 дополнительных кольца наружу (светло-серые, регулируемая прозрачность)
 *   ├── основное кольцо со слогами (grey-900 / grey-800, белые буквы)
 *   ├── 0–4 дополнительных кольца внутрь (светло-серые)
 *   └── центр: off-white с золотым знаком ММБ и подписью «Белецкого»
 *
 * Цвета по умолчанию взяты из Figma UI Kit:
 *   --color-grey-900  #2B2A29
 *   --color-grey-800  #434242
 *   --color-grey-700  #5B5B5B
 *   --color-grey-600  #727271
 *   --color-grey-500  #838383
 *   --color-grey-400  #ABABAB
 *   --color-off-white #FEFEFE
 *   --color-primary   #D9B601
 *
 * Использование:
 *   new MMBCircle("#circle", { syllables: [...], sounds: {...}, ... });
 */
class MMBCircle {
  constructor(container, opts = {}) {
    this.el = (typeof container === "string") ? document.querySelector(container) : container;
    this.opts = Object.assign({
      syllables: ["ТУ", "РЭ", "МО", "МИ", "ФА", "СО", "ЛО", "ЛЯ"],
      enabledSyllables: null,
      sounds: {},
      innerRings: 0,
      outerRings: 0,
      opacity: 0.55,
      centerImage: null,
      logoUrl: "/static/img/logo/logo-mark-gold.png",
      accent: "#D9B601",
      fontSize: 36,
      soundsOn: true,
      size: 560,
      sectorDark:  "#2B2A29",   // grey-900
      sectorLight: "#434242",   // grey-800
      ringGrey: ["#5B5B5B", "#727271", "#838383", "#ABABAB"],
      centerFill: "#FEFEFE",    // off-white
      strokeColor: "#FEFEFE",
      outerStroke: "#2B2A29",
      tickColor:   "#5B5B5B",
      showCenterLogo: true,
      showCenterScript: true,
      // Hybrid mode: используем готовую SVG-мандалу как фон + кликабельные секторы поверх
      useFigmaBackground: false,
      backgroundUrl: "/static/img/illustrations/mmb-circle.svg",
      // Кастомные кольца из БД: [{position, distance, syllables, color, opacity, sounds}, ...]
      customRings: [],
    }, opts);
    this.audio = {};
    if (this.opts.useFigmaBackground) {
      this.renderHybrid();
    } else {
      this.render();
    }
  }

  renderHybrid() {
    const o = this.opts;
    const size = o.size;
    const cx = size / 2, cy = size / 2;
    const ns = "http://www.w3.org/2000/svg";

    this.el.innerHTML = "";
    this.el.style.position = "relative";
    this.el.style.width = size + "px";
    this.el.style.maxWidth = "100%";
    this.el.style.aspectRatio = "1 / 1";

    // ===== Толщины колец =====
    const ringWidth     = size * 0.072;          // кастомные кольца на 10% уже
    const mainRingWidth = size * 0.096;          // основное кольцо без изменений (0.080 × 1.2)
    const ringGap       = size * 0.012;          // зазор между кольцами
    const ringStep      = ringWidth + ringGap;   // шаг для кастомных колец
    // Центр сужается, если есть внутренние кольца, чтобы они полностью помещались
    // между центральным диском и основным кольцом (а не перекрывались логотипом).
    const innerRingsList = (o.customRings || []).filter(r => r.position === "inner");
    const innerCount = innerRingsList.length;
    const R_mainIn      = size * 0.210;                  // фиксированный внутренний край основного кольца
    const R_mainOut     = R_mainIn + mainRingWidth;
    const R_outer       = R_mainOut + size * 0.005;
    let R_center        = size * 0.200;
    if (innerCount > 0) {
      const innerStack = innerCount * ringWidth + Math.max(0, innerCount - 1) * ringGap;
      R_center = R_mainIn - size * 0.008 - innerStack - size * 0.008;
      R_center = Math.max(size * 0.10, R_center);
    }
    const R_innerStroke = R_center * 1.025;
    const mandalaR      = R_outer;
    let maxRadius = mandalaR;
    const outerRings = (o.customRings || []).filter(r => r.position === "outer");
    if (outerRings.length > 0) {
      // По индексу — учитываем все внешние кольца, не зависит от distance
      maxRadius = mandalaR + ringStep * outerRings.length;
    }
    const pad = Math.max(0, maxRadius - size * 0.5) + 6;
    const vbSize = size + pad * 2;
    const vbStart = -pad;

    // ===== Нативная JS-мандала (полностью свой дизайн) =====
    const bgSvg = document.createElementNS(ns, "svg");
    bgSvg.setAttribute("viewBox", `${vbStart} ${vbStart} ${vbSize} ${vbSize}`);
    bgSvg.setAttribute("class", "mmb-circle-bg-native");
    bgSvg.style.cssText = `position: absolute; inset: 0; width: 100%; height: 100%;`;

    const defs = document.createElementNS(ns, "defs");
    // Импорт Sacramento прямо в SVG — гарантия что шрифт примерится
    const fontStyle = document.createElementNS(ns, "style");
    fontStyle.textContent = `@import url('https://fonts.googleapis.com/css2?family=Sacramento&display=swap');`;
    defs.appendChild(fontStyle);
    // Радиальный градиент центрального белого
    const centerGrad = document.createElementNS(ns, "radialGradient");
    centerGrad.setAttribute("id", "mmbCenterGrad");
    centerGrad.setAttribute("cx", "50%"); centerGrad.setAttribute("cy", "38%"); centerGrad.setAttribute("r", "62%");
    centerGrad.innerHTML = `<stop offset="0%" stop-color="#FFFFFF"/><stop offset="100%" stop-color="#EFEEEA"/>`;
    defs.appendChild(centerGrad);
    // Градиенты с явной разницей яркости — чтобы шахматка была заметна
    const sectorDark = document.createElementNS(ns, "linearGradient");
    sectorDark.setAttribute("id", "mmbSectorDark");
    sectorDark.setAttribute("x1", "50%"); sectorDark.setAttribute("y1", "0%");
    sectorDark.setAttribute("x2", "50%"); sectorDark.setAttribute("y2", "100%");
    sectorDark.innerHTML = `<stop offset="0%" stop-color="#0F0E0D"/><stop offset="100%" stop-color="#1F1E1D"/>`;
    defs.appendChild(sectorDark);
    const sectorLight = document.createElementNS(ns, "linearGradient");
    sectorLight.setAttribute("id", "mmbSectorLight");
    sectorLight.setAttribute("x1", "50%"); sectorLight.setAttribute("y1", "0%");
    sectorLight.setAttribute("x2", "50%"); sectorLight.setAttribute("y2", "100%");
    sectorLight.innerHTML = `<stop offset="0%" stop-color="#3A3938"/><stop offset="100%" stop-color="#5B5B5B"/>`;
    defs.appendChild(sectorLight);
    // Клип-круг по границе центрального диска — картинка не выйдет за пределы
    const centerClipId = "mmbCenterClip-" + Math.random().toString(36).slice(2, 8);
    const centerClip = document.createElementNS(ns, "clipPath");
    centerClip.setAttribute("id", centerClipId);
    const centerClipCircle = document.createElementNS(ns, "circle");
    centerClipCircle.setAttribute("cx", cx);
    centerClipCircle.setAttribute("cy", cy);
    centerClipCircle.setAttribute("r", R_center);
    centerClip.appendChild(centerClipCircle);
    defs.appendChild(centerClip);
    bgSvg.appendChild(defs);

    // R_center / R_mainIn / R_mainOut / R_outer уже посчитаны выше — используем их.

    // ----- Внешняя тонкая обводка вплотную к основному кольцу -----
    const outer = document.createElementNS(ns, "circle");
    outer.setAttribute("cx", cx); outer.setAttribute("cy", cy);
    outer.setAttribute("r", R_outer);
    outer.setAttribute("fill", "none");
    outer.setAttribute("stroke", "#2B2A29");
    outer.setAttribute("stroke-width", "0.9");
    bgSvg.appendChild(outer);

    const SYL_COUNT = (o.syllables && o.syllables.length) ? o.syllables.length : 12;
    const hasCustomRings = (o.customRings || []).length > 0;
    const mainCellColors = o.mainCellColors || {};

    // ----- Основное кольцо со слогами -----
    const step = (Math.PI * 2) / SYL_COUNT;
    const offset = -Math.PI / 2 - step / 2;
    // Адаптивный размер шрифта: ограничиваем и толщиной, и угловой шириной сектора
    const mainRMid = (R_mainOut + R_mainIn) / 2;
    const mainArcMid = step * mainRMid;     // длина дуги по середине кольца
    const mainFontSize = Math.max(9, Math.min(mainRingWidth * 0.46, mainArcMid * 0.65));
    // Показывать буквы слогов на основном кольце? По умолчанию — да
    const showMainLabels = (o.showMainLabels !== false);
    for (let i = 0; i < SYL_COUNT; i++) {
      const a0 = offset + step * i;
      const a1 = a0 + step;
      const path = this._arcPath(cx, cy, R_mainOut, R_mainIn, a0, a1);
      const sector = document.createElementNS(ns, "path");
      sector.setAttribute("d", path);
      // Индивидуальный цвет клетки основного круга перекрывает шахматку
      const syl = o.syllables && o.syllables[i];
      const cellFill = (syl && mainCellColors[syl]) || (i % 2 === 0 ? "#1A1A1A" : "#5B5B5B");
      sector.setAttribute("fill", cellFill);
      bgSvg.appendChild(sector);

      // Слог — рисуем только если включён показ подписей
      if (showMainLabels && o.syllables && o.syllables[i]) {
        const mid = (a0 + a1) / 2;
        const tp = this._polar(cx, cy, mainRMid, mid);
        const text = document.createElementNS(ns, "text");
        text.setAttribute("x", tp.x);
        text.setAttribute("y", tp.y);
        text.setAttribute("text-anchor", "middle");
        text.setAttribute("dominant-baseline", "central");
        text.setAttribute("fill", "#FEFEFE");
        text.setAttribute("font-size", mainFontSize);
        text.setAttribute("font-weight", "600");
        text.setAttribute("font-family", "Manrope, system-ui, sans-serif");
        text.setAttribute("letter-spacing", "0.5");
        text.setAttribute("pointer-events", "none");
        text.textContent = o.syllables[i];
        bgSvg.appendChild(text);
      }
    }

    // ----- Двойная обводка вокруг центра: золотая снаружи + тёмная плотная -----
    const innerStrokeGold = document.createElementNS(ns, "circle");
    innerStrokeGold.setAttribute("cx", cx); innerStrokeGold.setAttribute("cy", cy);
    innerStrokeGold.setAttribute("r", R_innerStroke);
    innerStrokeGold.setAttribute("fill", "none");
    innerStrokeGold.setAttribute("stroke", "#D9B601");
    innerStrokeGold.setAttribute("stroke-width", "1.4");
    innerStrokeGold.setAttribute("opacity", "0.55");
    bgSvg.appendChild(innerStrokeGold);

    // ----- Центральный белый круг с градиентом -----
    const center = document.createElementNS(ns, "circle");
    center.setAttribute("cx", cx); center.setAttribute("cy", cy);
    center.setAttribute("r", R_center);
    center.setAttribute("fill", "url(#mmbCenterGrad)");
    center.setAttribute("stroke", "#2B2A29");
    center.setAttribute("stroke-width", "0.8");
    bgSvg.appendChild(center);

    if (o.centerImage) {
      // Пользовательская картинка в центре — вписывается в самый маленький круг (R_center)
      const r = R_center;
      const img = document.createElementNS(ns, "image");
      img.setAttribute("x", cx - r);
      img.setAttribute("y", cy - r);
      img.setAttribute("width", r * 2);
      img.setAttribute("height", r * 2);
      img.setAttributeNS("http://www.w3.org/1999/xlink", "href", o.centerImage);
      img.setAttribute("clip-path", `url(#${centerClipId})`);
      // meet — вписать целиком (не обрезая по краям), сохраняя пропорции
      img.setAttribute("preserveAspectRatio", "xMidYMid meet");
      bgSvg.appendChild(img);
    } else {
      // ----- Логотип-волна побольше, подпись Sacramento покрупнее -----
      if (o.showCenterLogo && o.logoUrl) {
        const logoW = R_center * 1.05;
        const logoH = logoW * 0.55;
        const logo = document.createElementNS(ns, "image");
        logo.setAttribute("x", cx - logoW / 2);
        logo.setAttribute("y", cy - logoH * 0.95);
        logo.setAttribute("width", logoW);
        logo.setAttribute("height", logoH);
        logo.setAttributeNS("http://www.w3.org/1999/xlink", "href", o.logoUrl);
        logo.setAttribute("preserveAspectRatio", "xMidYMid meet");
        bgSvg.appendChild(logo);
      }
      if (o.showCenterScript) {
        const sub = document.createElementNS(ns, "text");
        sub.setAttribute("x", cx);
        sub.setAttribute("y", cy + R_center * 0.50);
        sub.setAttribute("text-anchor", "middle");
        sub.setAttribute("font-size", R_center * 0.30);
        sub.setAttribute("font-weight", "400");
        sub.setAttribute("font-style", "italic");
        sub.setAttribute("style", `font-family: 'Sacramento', 'Brush Script MT', 'Comic Sans MS', cursive;`);
        sub.setAttribute("fill", "#2B2A29");
        sub.textContent = "Белецкого";
        bgSvg.appendChild(sub);
      }
    }

    this.el.appendChild(bgSvg);

    // SVG-overlay с прозрачными секторами поверх мандалы — с тем же расширенным viewBox
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", `${vbStart} ${vbStart} ${vbSize} ${vbSize}`);
    svg.setAttribute("class", "mmb-circle-overlay");
    svg.style.cssText = `
      position: absolute; inset: 0;
      width: 100%; height: 100%;
    `;

    // ----- Кастомные кольца ПОВЕРХ Figma-мандалы -----
    // Используем те же константы что выше (mandalaR, ringWidth, ringGap, ringStep).
    const rings = o.customRings || [];

    // Внешние кольца — сортируем по distance, потом по id для стабильности дубликатов.
    // Используем индекс позиции (а не distance) для размещения, чтобы дубликаты не накладывались.
    const sortedOuter = rings.filter(r => r.position === "outer")
      .sort((a, b) => (a.distance - b.distance) || ((a.id || 0) - (b.id || 0)));
    sortedOuter.forEach((r, idx) => {
      const rOuter = mandalaR + ringStep * (idx + 1);
      this._customSectorRing(svg, cx, cy, rOuter, ringWidth, r);
    });

    // Внутренние кольца — то же самое
    const sortedInner = rings.filter(r => r.position === "inner")
      .sort((a, b) => (a.distance - b.distance) || ((a.id || 0) - (b.id || 0)));
    sortedInner.forEach((r, idx) => {
      const rOuter = R_mainIn - size * 0.008 - idx * ringStep;
      const rInner = rOuter - ringWidth;
      if (rInner > R_center + size * 0.004) {
        this._customSectorRing(svg, cx, cy, rOuter, ringWidth, r);
      }
    });

    // ----- Невидимые кликабельные секторы — строго по основному кольцу -----
    const count = o.syllables.length;
    if (count > 0) {
      const rOuter = R_mainOut;   // ровно внешний край основного кольца
      const rInner = R_mainIn;    // ровно внутренний край
      const step = (Math.PI * 2) / count;
      const offset = -Math.PI / 2 - step / 2;

      for (let i = 0; i < count; i++) {
        const a0 = offset + step * i;
        const a1 = a0 + step;
        const enabled = !o.enabledSyllables || o.enabledSyllables[i] !== false;

        const sector = document.createElementNS(ns, "path");
        sector.setAttribute("d", this._arcPath(cx, cy, rOuter, rInner, a0, a1));
        sector.setAttribute("fill", "rgba(217, 182, 1, 0)");
        sector.setAttribute("class", "mmb-sector");
        sector.dataset.idx = i;
        sector.dataset.syllable = o.syllables[i] || "";
        sector.style.cursor = enabled ? "pointer" : "default";
        sector.style.transition = "fill .25s ease, filter .25s ease";

        if (enabled) {
          sector.addEventListener("mouseenter", () => {
            sector.setAttribute("fill", "rgba(217, 182, 1, 0.20)");
          });
          sector.addEventListener("mouseleave", () => {
            sector.setAttribute("fill", "rgba(217, 182, 1, 0)");
          });
          sector.addEventListener("click", () => {
            sector.setAttribute("fill", "rgba(217, 182, 1, 0.65)");
            setTimeout(() => {
              sector.setAttribute("fill", "rgba(217, 182, 1, 0)");
            }, 500);
            this._onTap(i);
          });
        }
        svg.appendChild(sector);
      }
    }

    this.el.appendChild(svg);
    this.svg = svg;
  }

  render() {
    const o = this.opts;
    const size = o.size;
    const cx = size / 2, cy = size / 2;
    const baseR = size * 0.40;
    const ringStep = size * 0.045;
    const innerR = size * 0.18;

    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", `0 0 ${size} ${size}`);
    svg.setAttribute("class", "mmb-circle-svg");
    svg.style.maxWidth = "100%";
    svg.style.height = "auto";

    // clipPath для центральной картинки
    const defs = document.createElementNS(ns, "defs");
    const clipId = `mmb-clip-${Math.random().toString(36).slice(2, 7)}`;
    const clip = document.createElementNS(ns, "clipPath");
    clip.setAttribute("id", clipId);
    const cc = document.createElementNS(ns, "circle");
    cc.setAttribute("cx", cx); cc.setAttribute("cy", cy);
    cc.setAttribute("r", innerR - 4);
    clip.appendChild(cc);
    defs.appendChild(clip);
    svg.appendChild(defs);

    // Кастомные кольца наружу — рендерятся СРАЗУ (раньше декоративных) чтобы попасть под штрихи.
    const ringStep2 = ringStep * 1.05;
    const outerCustom = (o.customRings || []).filter(r => r.position === "outer")
      .sort((a, b) => a.distance - b.distance);
    outerCustom.forEach(r => {
      const rOuter = baseR + ringStep * 1.4 + ringStep2 * r.distance;
      this._customSectorRing(svg, cx, cy, rOuter, ringStep * 0.95, r);
    });

    // Доп. (легаси) кольца наружу (числовые)
    for (let i = o.outerRings; i >= 1; i--) {
      const rOuter = baseR + ringStep * (i + 1);
      this._ring(svg, cx, cy, rOuter, ringStep * 0.9, o.syllables.length, {
        fill: o.ringGrey[Math.min(i - 1, o.ringGrey.length - 1)],
        opacity: o.opacity,
      });
    }

    // Основное кольцо со слогами
    this._sectorRing(svg, cx, cy, baseR, ringStep * 1.55, o.syllables.length, {
      labels: o.syllables,
      enabled: o.enabledSyllables,
      labelSize: o.fontSize,
      accent: o.accent,
      dark: o.sectorDark,
      light: o.sectorLight,
      stroke: o.strokeColor,
      onTap: (idx) => this._onTap(idx),
    });

    // Кастомные кольца внутрь
    const innerCustom = (o.customRings || []).filter(r => r.position === "inner")
      .sort((a, b) => a.distance - b.distance);
    innerCustom.forEach(r => {
      const rOuter = baseR - ringStep * 1.55 - ringStep2 * (r.distance - 0.1);
      this._customSectorRing(svg, cx, cy, rOuter, ringStep * 0.95, r);
    });

    // Доп. (легаси) кольца внутрь
    for (let i = 1; i <= o.innerRings; i++) {
      const rOuter = baseR - ringStep * 1.55 - ringStep * (i - 0.1);
      this._ring(svg, cx, cy, rOuter, ringStep * 0.9, o.syllables.length, {
        fill: o.ringGrey[Math.min(i - 1, o.ringGrey.length - 1)],
        opacity: o.opacity,
      });
    }

    // Тонкая внешняя окантовка + один аккуратный штрих на сектор
    this._outerDecoration(
      svg, cx, cy,
      baseR + ringStep * (o.outerRings + 1.6),
      o.syllables.length,
      o.outerStroke,
      o.tickColor
    );

    // Центр: off-white подложка с тонкой обводкой
    const centerBg = document.createElementNS(ns, "circle");
    centerBg.setAttribute("cx", cx);
    centerBg.setAttribute("cy", cy);
    centerBg.setAttribute("r", innerR);
    centerBg.setAttribute("fill", o.centerFill);
    centerBg.setAttribute("stroke", o.sectorDark);
    centerBg.setAttribute("stroke-width", "0.8");
    svg.appendChild(centerBg);

    if (o.centerImage) {
      // Кастомная картинка под маской круга
      const img = document.createElementNS(ns, "image");
      const r = innerR - 4;
      img.setAttribute("x", cx - r);
      img.setAttribute("y", cy - r);
      img.setAttribute("width", r * 2);
      img.setAttribute("height", r * 2);
      img.setAttributeNS("http://www.w3.org/1999/xlink", "href", o.centerImage);
      img.setAttribute("clip-path", `url(#${clipId})`);
      img.setAttribute("preserveAspectRatio", "xMidYMid slice");
      svg.appendChild(img);
    } else {
      // Золотой знак ММБ + подпись «Белецкого»
      if (o.showCenterLogo && o.logoUrl) {
        const logoSize = innerR * 1.0;
        const logo = document.createElementNS(ns, "image");
        logo.setAttribute("x", cx - logoSize / 2);
        logo.setAttribute("y", cy - logoSize * 0.6);
        logo.setAttribute("width", logoSize);
        logo.setAttribute("height", logoSize * 0.7);
        logo.setAttributeNS("http://www.w3.org/1999/xlink", "href", o.logoUrl);
        logo.setAttribute("preserveAspectRatio", "xMidYMid meet");
        svg.appendChild(logo);
      }

      if (o.showCenterScript) {
        const sub = document.createElementNS(ns, "text");
        sub.setAttribute("x", cx);
        sub.setAttribute("y", cy + innerR * 0.55);
        sub.setAttribute("text-anchor", "middle");
        sub.setAttribute("font-size", Math.max(14, innerR * 0.32));
        sub.setAttribute("font-family", "'Sacramento', 'Cormorant Garamond', cursive");
        sub.setAttribute("fill", o.sectorDark);
        sub.textContent = "Белецкого";
        svg.appendChild(sub);
      }
    }

    this.el.innerHTML = "";
    this.el.appendChild(svg);
    this.svg = svg;
  }

  _sectorRing(svg, cx, cy, rOuter, thickness, count, conf) {
    const rInner = rOuter - thickness;
    const step = (Math.PI * 2) / count;
    const offset = -Math.PI / 2 - step / 2;
    const ns = "http://www.w3.org/2000/svg";

    for (let i = 0; i < count; i++) {
      const a0 = offset + step * i;
      const a1 = a0 + step;
      const enabled = !conf.enabled || conf.enabled[i] !== false;
      const baseFill = i % 2 === 0 ? conf.dark : conf.light;
      const fill = enabled ? baseFill : "#C5C6C6";

      const path = this._arcPath(cx, cy, rOuter, rInner, a0, a1);
      const sector = document.createElementNS(ns, "path");
      sector.setAttribute("d", path);
      sector.setAttribute("fill", fill);
      sector.setAttribute("stroke", conf.stroke);
      sector.setAttribute("stroke-width", "1.2");
      sector.dataset.idx = i;
      sector.style.cursor = enabled ? "pointer" : "default";
      sector.style.transition = "fill .25s ease, filter .25s ease";

      if (enabled) {
        sector.addEventListener("mouseenter", () => {
          sector.style.filter = "brightness(1.15)";
        });
        sector.addEventListener("mouseleave", () => {
          sector.style.filter = "";
        });
        sector.addEventListener("click", () => {
          sector.setAttribute("fill", conf.accent);
          sector.style.filter = "drop-shadow(0 0 6px rgba(217, 182, 1, 0.6))";
          setTimeout(() => {
            sector.setAttribute("fill", baseFill);
            sector.style.filter = "";
          }, 420);
          if (conf.onTap) conf.onTap(i);
        });
      }
      svg.appendChild(sector);

      // буква слога
      const mid = (a0 + a1) / 2;
      const rMid = (rOuter + rInner) / 2;
      const tp = this._polar(cx, cy, rMid, mid);
      const text = document.createElementNS(ns, "text");
      text.setAttribute("x", tp.x);
      text.setAttribute("y", tp.y);
      text.setAttribute("text-anchor", "middle");
      text.setAttribute("dominant-baseline", "central");
      text.setAttribute("fill", enabled ? "#FEFEFE" : "#838383");
      text.setAttribute("font-size", conf.labelSize);
      text.setAttribute("font-weight", "700");
      text.setAttribute("font-family", "Manrope, system-ui, sans-serif");
      text.setAttribute("letter-spacing", "0.5");
      text.setAttribute("pointer-events", "none");
      text.textContent = conf.labels[i] || "";
      svg.appendChild(text);
    }
  }

  _customSectorRing(svg, cx, cy, rOuter, thickness, ring) {
    // Кольцо с собственными слогами и звуками из БД
    const o = this.opts;
    const ns = "http://www.w3.org/2000/svg";
    const syl = (ring.syllables || []).filter(Boolean);
    if (!syl.length) return;
    const count = syl.length;
    const rInner = rOuter - thickness;
    const step = (Math.PI * 2) / count;
    const offset = -Math.PI / 2 - step / 2;
    const baseFill = ring.color || "#838383";
    const opacity = (ring.opacity == null) ? 0.6 : ring.opacity;
    const isDark  = this._isDarkColor(baseFill);
    const cellColors = ring.cellColors || {};

    // Группа для удобной z-манипуляции при клике.
    // data-ring-suffix — "1"/"-1"/"2"/... — используется мелодией для подсветки
    // конкретного кольца по токену вида "ТУ-1", "РЭ2".
    const ringGroup = document.createElementNS(ns, "g");
    ringGroup.setAttribute("class", "mmb-custom-ring");
    const _dist = ring.distance || 1;
    ringGroup.dataset.ringSuffix = (ring.position === "inner" ? "-" : "") + _dist;
    svg.appendChild(ringGroup);

    // Адаптивный шрифт слога — учитываем и толщину, и длину дуги по середине
    const rMid     = (rOuter + rInner) / 2;
    const arcMid   = step * rMid;
    const fontSize = Math.max(8, Math.min(thickness * 0.55, arcMid * 0.62));

    for (let i = 0; i < count; i++) {
      const a0 = offset + step * i;
      const a1 = a0 + step;
      const path = this._arcPath(cx, cy, rOuter, rInner, a0, a1);

      // Индивидуальный цвет клетки перекрывает общий цвет кольца
      const cellFill = cellColors[syl[i]] || baseFill;
      const cellIsDark = this._isDarkColor(cellFill);

      const sector = document.createElementNS(ns, "path");
      sector.setAttribute("d", path);
      sector.setAttribute("fill", cellFill);
      sector.setAttribute("opacity", opacity);
      sector.setAttribute("stroke", cellIsDark ? "#3A3A39" : "#2B2A29");
      sector.setAttribute("stroke-width", "0.5");
      sector.dataset.syllable = syl[i];
      sector.style.cursor = "pointer";
      sector.style.transition = "opacity .15s ease, fill .15s ease, filter .15s ease";

      sector.addEventListener("mouseenter", () => {
        sector.setAttribute("opacity", Math.min(1, opacity + 0.25));
        sector.style.filter = "brightness(1.08)";
      });
      sector.addEventListener("mouseleave", () => {
        sector.setAttribute("opacity", opacity);
        sector.style.filter = "";
      });
      sector.addEventListener("click", () => {
        // Поднимаем кликнутое кольцо НАД остальными, чтобы золотая вспышка не пряталась
        svg.appendChild(ringGroup);
        sector.setAttribute("fill", o.accent || "#D9B601");
        sector.setAttribute("opacity", 1);
        sector.style.filter = "drop-shadow(0 0 8px " + (o.accent || "#D9B601") + "aa)";
        setTimeout(() => {
          sector.setAttribute("fill", cellFill);
          sector.setAttribute("opacity", opacity);
          sector.style.filter = "";
        }, 420);
        this._playSyllable(syl[i], ring.sounds || {}, ring.fadeBeats || {});
      });
      ringGroup.appendChild(sector);

      // Если чёрточки выключены — рисуем букву слога посередине сектора
      if (!ring.showTicks) {
        const mid = (a0 + a1) / 2;
        const tp = this._polar(cx, cy, rMid, mid);
        const text = document.createElementNS(ns, "text");
        text.setAttribute("x", tp.x);
        text.setAttribute("y", tp.y);
        text.setAttribute("text-anchor", "middle");
        text.setAttribute("dominant-baseline", "central");
        text.setAttribute("fill", cellIsDark ? "#FEFEFE" : "#1F1E1D");
        text.setAttribute("font-size", fontSize);
        text.setAttribute("font-weight", "600");
        text.setAttribute("font-family", "Manrope, system-ui, sans-serif");
        text.setAttribute("letter-spacing", "0.5");
        text.setAttribute("pointer-events", "none");
        text.textContent = syl[i];
        ringGroup.appendChild(text);
      }
    }

    // Одна чёрточка-дуга по центру каждого сектора, параллельно окружности
    if (ring.showTicks) {
      const stroke = isDark ? "#FEFEFE" : "#1F1E1D";
      const angSpan = step * 0.55;
      const r = rMid;
      const tickWidth = Math.max(2.5, thickness * 0.18);
      for (let i = 0; i < count; i++) {
        const angCenter = offset + step * i + step / 2;
        const a0 = angCenter - angSpan / 2;
        const a1 = angCenter + angSpan / 2;
        const p0 = this._polar(cx, cy, r, a0);
        const p1 = this._polar(cx, cy, r, a1);
        const d = `M ${p0.x} ${p0.y} A ${r} ${r} 0 0 1 ${p1.x} ${p1.y}`;
        const arc = document.createElementNS(ns, "path");
        arc.setAttribute("d", d);
        arc.setAttribute("stroke", stroke);
        arc.setAttribute("stroke-width", tickWidth);
        arc.setAttribute("stroke-linecap", "round");
        arc.setAttribute("fill", "none");
        arc.setAttribute("pointer-events", "none");
        ringGroup.appendChild(arc);
      }
    }
  }

  _isDarkColor(hex) {
    if (!hex || typeof hex !== "string") return true;
    const m = hex.match(/^#?([a-f0-9]{6}|[a-f0-9]{3})$/i);
    if (!m) return true;
    let h = m[1];
    if (h.length === 3) h = h.split("").map(c => c + c).join("");
    const r = parseInt(h.slice(0, 2), 16);
    const g = parseInt(h.slice(2, 4), 16);
    const b = parseInt(h.slice(4, 6), 16);
    // Простая оценка яркости (perception-weighted)
    return (0.299 * r + 0.587 * g + 0.114 * b) < 140;
  }

  _playSyllable(syllable, ringSounds, ringFadeBeats) {
    // Приоритет: звук кольца → общий sounds → синтез
    const o = this.opts;
    if (!o.soundsOn) return;
    // Ищем fade: сначала специфичный для клетки кольца, потом для основного слога
    const fadeBeats = (ringFadeBeats && ringFadeBeats[syllable])
                   || (o.mainFadeBeats && o.mainFadeBeats[syllable])
                   || 0;
    if (ringSounds && ringSounds[syllable]) {
      this._playFile(ringSounds[syllable], fadeBeats);
      return;
    }
    if (o.sounds && o.sounds[syllable]) {
      this._playFile(o.sounds[syllable], fadeBeats);
      return;
    }
    // Fallback: синтез по индексу в общем списке
    const idx = (o.syllables || []).indexOf(syllable);
    if (idx >= 0) this._playTone(idx, o.syllables.length, fadeBeats);
  }

  _fadeSeconds(fadeBeats) {
    const o = this.opts;
    const bpm = Math.max(20, Math.min(300, o.tempoBpm || 100));
    return Math.max(0, (fadeBeats || 0)) * 60 / bpm;
  }

  _playFile(url, fadeBeats) {
    const fadeSec = this._fadeSeconds(fadeBeats);
    if (fadeSec <= 0) {
      // Обычное воспроизведение — играет столько, сколько длится сам файл
      try { new Audio(url).play().catch(() => {}); } catch (e) {}
      return;
    }
    // WebAudio + GainNode → плавное затухание к концу fadeSec секунд
    try {
      if (!this._ac) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) { new Audio(url).play().catch(() => {}); return; }
        this._ac = new AC();
      }
      const ac = this._ac;
      if (ac.state === "suspended") ac.resume();
      const audio = new Audio(url);
      audio.crossOrigin = "anonymous";
      const src = ac.createMediaElementSource(audio);
      const gain = ac.createGain();
      src.connect(gain).connect(ac.destination);
      const now = ac.currentTime;
      gain.gain.setValueAtTime(1, now);
      gain.gain.linearRampToValueAtTime(0.0001, now + fadeSec);
      audio.play().catch(() => {});
      setTimeout(() => { try { audio.pause(); audio.src = ""; } catch (e) {} }, (fadeSec + 0.05) * 1000);
    } catch (e) {
      // Fallback без WebAudio — просто играем полный файл
      try { new Audio(url).play().catch(() => {}); } catch (e2) {}
    }
  }

  _ring(svg, cx, cy, rOuter, thickness, count, conf) {
    const rInner = rOuter - thickness;
    const step = (Math.PI * 2) / count;
    const offset = -Math.PI / 2 - step / 2;
    const ns = "http://www.w3.org/2000/svg";

    for (let i = 0; i < count; i++) {
      const a0 = offset + step * i;
      const a1 = a0 + step;
      const path = this._arcPath(cx, cy, rOuter, rInner, a0, a1);
      const p = document.createElementNS(ns, "path");
      p.setAttribute("d", path);
      p.setAttribute("fill", conf.fill);
      p.setAttribute("opacity", conf.opacity);
      p.setAttribute("stroke", "#FEFEFE");
      p.setAttribute("stroke-width", "0.8");
      svg.appendChild(p);
    }
  }

  _outerDecoration(svg, cx, cy, r, count, ringStroke, tickStroke) {
    const ns = "http://www.w3.org/2000/svg";

    // Тонкая внешняя окантовка
    const outerCircle = document.createElementNS(ns, "circle");
    outerCircle.setAttribute("cx", cx);
    outerCircle.setAttribute("cy", cy);
    outerCircle.setAttribute("r", r);
    outerCircle.setAttribute("fill", "none");
    outerCircle.setAttribute("stroke", ringStroke);
    outerCircle.setAttribute("stroke-width", "1");
    outerCircle.setAttribute("opacity", "0.85");
    svg.appendChild(outerCircle);

    // Один аккуратный штрих на каждый сектор (между секторами)
    const step = (Math.PI * 2) / count;
    const offset = -Math.PI / 2 - step / 2;
    for (let i = 0; i < count; i++) {
      const a = offset + step * i;
      const x1 = cx + (r - 8) * Math.cos(a);
      const y1 = cy + (r - 8) * Math.sin(a);
      const x2 = cx + (r + 6) * Math.cos(a);
      const y2 = cy + (r + 6) * Math.sin(a);
      const line = document.createElementNS(ns, "line");
      line.setAttribute("x1", x1); line.setAttribute("y1", y1);
      line.setAttribute("x2", x2); line.setAttribute("y2", y2);
      line.setAttribute("stroke", tickStroke);
      line.setAttribute("stroke-width", "1.5");
      line.setAttribute("stroke-linecap", "round");
      svg.appendChild(line);
    }
  }

  _arcPath(cx, cy, rOuter, rInner, a0, a1) {
    const p0 = this._polar(cx, cy, rOuter, a0);
    const p1 = this._polar(cx, cy, rOuter, a1);
    const p2 = this._polar(cx, cy, rInner, a1);
    const p3 = this._polar(cx, cy, rInner, a0);
    const large = (a1 - a0) > Math.PI ? 1 : 0;
    return [
      `M ${p0.x} ${p0.y}`,
      `A ${rOuter} ${rOuter} 0 ${large} 1 ${p1.x} ${p1.y}`,
      `L ${p2.x} ${p2.y}`,
      `A ${rInner} ${rInner} 0 ${large} 0 ${p3.x} ${p3.y}`,
      "Z",
    ].join(" ");
  }

  _polar(cx, cy, r, a) {
    return { x: cx + r * Math.cos(a), y: cy + r * Math.sin(a) };
  }

  _onTap(idx) {
    const o = this.opts;
    const { syllables, sounds, soundsOn } = o;
    const s = syllables[idx];
    const fadeBeats = (o.mainFadeBeats && o.mainFadeBeats[s]) || 0;
    if (soundsOn) {
      if (sounds && sounds[s]) {
        // Реальная запись слога (если есть в БД)
        this._playFile(sounds[s], fadeBeats);
      } else {
        // Fallback: синтезировать ноту через Web Audio API
        this._playTone(idx, syllables.length, fadeBeats);
      }
    }
    this.el.dispatchEvent(new CustomEvent("mmb:tap", { detail: { index: idx, syllable: s } }));
  }

  _playTone(idx, total, fadeBeats) {
    try {
      // Один AudioContext на класс — переиспользуем
      if (!this._ac) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        this._ac = new AC();
      }
      const ac = this._ac;
      if (ac.state === "suspended") ac.resume();

      // Hroматическая шкала от C4 вверх; ТУ=индекс 0 → C4=261.63 Hz
      const semitone = idx % 12;
      const freq = 261.63 * Math.pow(2, semitone / 12);

      // Если задан fade в долях темпа — используем его, иначе стандартные 0.7 / 0.5 с
      const fadeSec = this._fadeSeconds(fadeBeats);
      const releaseMain = fadeSec > 0 ? fadeSec : 0.7;
      const releaseHarm = fadeSec > 0 ? fadeSec : 0.5;

      const now = ac.currentTime;
      const osc = ac.createOscillator();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now);

      // Лёгкая обертональная окраска (немного «теплоты»)
      const osc2 = ac.createOscillator();
      osc2.type = "triangle";
      osc2.frequency.setValueAtTime(freq * 2, now);

      // Envelope: быстрый attack, мягкий release
      const gain = ac.createGain();
      const gain2 = ac.createGain();
      gain.gain.setValueAtTime(0, now);
      gain.gain.linearRampToValueAtTime(0.22, now + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + releaseMain);
      gain2.gain.setValueAtTime(0, now);
      gain2.gain.linearRampToValueAtTime(0.05, now + 0.015);
      gain2.gain.exponentialRampToValueAtTime(0.0001, now + releaseHarm);

      osc.connect(gain).connect(ac.destination);
      osc2.connect(gain2).connect(ac.destination);
      osc.start(now);
      osc2.start(now);
      osc.stop(now + Math.max(releaseMain, releaseHarm) + 0.05);
      osc2.stop(now + Math.max(releaseMain, releaseHarm) + 0.05);
    } catch (e) { /* silent */ }
  }
}

window.MMBCircle = MMBCircle;
