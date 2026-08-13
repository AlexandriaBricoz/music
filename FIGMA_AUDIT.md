# Figma ↔ Проект — аудит соответствия

**Figma-файл:** "Matrici Muziki" (`AccPJ0lnXU6pCNJk9GgM6v`)
**Дата аудита:** 2026-06-27
**Всего фреймов в Figma:** 30 (20 desktop + 10 mobile) + UI Kit

Статусы:
- ✅ — шаблон есть, требует pixel-perfect-сверки
- 🟡 — шаблон-черновик, далеко от макета
- 🔴 — шаблона нет
- ❓ — нужно уточнение

---

## Desktop (1440)

| Figma node | Имя фрейма | Размер | Ref (figma_refs/) | Шаблон | LOC | Статус | Комментарий |
|---|---|---|---|---|---|---|---|
| `1:2` | Landing | 1440×6385 | `1_2__Landing.png` | `landing.html` | 191 | 🟡 | Самая большая страница (6.4k px), 191 строка вёрстки — много блоков наверняка упущено |
| `22:40` | All courses | 1440×3998 | `22_40__All_courses.png` | `all_courses.html` | 76 | 🟡 | 76 строк под 4000px макет — мало |
| `25:857` | Login | ~1440×1132 | `25_857__Login.png` | `login.html` | 26 | 🟡 | Скорее всего голая форма |
| `37:17` | My courses | 1440×1630 | `37_17__My_courses.png` | `my_courses.html` | 52 | 🟡 | ЛК — нужны карточки прогресса, «продолжить просмотр» |
| `38:188` | All courses (profile) | 1440×2827 | `38_188__All_coursesprofile.png` | `all_courses_profile.html` | **2** | 🔴 | **Пустышка!** Файл только `{% extends %}` без контента |
| `48:114` | Course | 1440×1674 | `48_114__Course.png` | `course_detail.html` | 67 | 🟡 | Главы/уроки/материалы — мало строк |
| `48:377` | VideoCourse | 1440×2597 | `48_377__VideoCourse.png` | `lesson.html` | 110 | 🟡 | Плеер + комменты + сайдбар — нужно сверять |
| `61:2` | bonus | 1440×3811 | `61_2__bonus.png` | `bonus.html` | 120 | 🟡 | Большой экран с наградами и доской почёта |
| `66:457` | Homework circle | 1440×1696 | `66_457__Homework_circle.png` | `homework_circle.html` | 40 | 🟡 | Интерактивный круг ММБ — проверить SVG/JS |
| `93:1257` | change profile (user) | 1440×1505 | `93_1257__change_profile.png` | `profile.html` | 79 | 🟡 | Профиль ученика |
| `74:604` | **UI kit** | 1920×4881 | `74_604__UI_kit.png` | — | — | 🔴 | Нет styleguide-страницы — сделать `/_styleguide/` |

## Admin (1440)

| Figma node | Имя | Ref | Шаблон | LOC | Статус | Комментарий |
|---|---|---|---|---|---|---|
| `93:2` | Login (admin) | `93_2__Loginadmin.png` | `login_admin.html` | 26 | 🟡 | Голая форма |
| `93:194` | users | `93_194__users.png` | `users_list.html` | 58 | 🟡 | Таблица пользователей |
| `48:836` | change profile (admin) | `48_836__change_profileadmin.png` | — | — | ❓ | 6 разных «change profile (admin)» в Figma — нужно понять, это секции/состояния одной страницы или разные экраны |
| `93:1504` | change profile (admin) | `93_1504__change_profileadmin.png` | — | — | ❓ | см. выше |
| `93:2355` | change profile (admin) | `93_2355__change_profileadmin.png` | — | — | ❓ | см. выше |
| `97:272` | change profile (admin) | `97_272__change_profileadmin.png` | — | — | ❓ | см. выше |
| `97:512` | change profile (admin) | `97_512__change_profileadmin.png` | — | — | ❓ | см. выше |
| `97:739` | change profile (admin) | `97_739__change_profileadmin.png` | — | — | ❓ | 1440×6395 — самая большая, возможно основная админ-форма |
| `99:1554` | change profile (admin) | `99_1554__change_profileadmin.png` | — | — | ❓ | см. выше |

## Mobile (390) — **ни одного PNG в figma_refs/**

| Figma node | Имя | Размер | Ref | Шаблон | Статус |
|---|---|---|---|---|---|
| `73:244` | Landing (mobile) | 390×5994 | 🔴 нет | — | 🔴 |
| `73:521` | All courses (mobile) | 390×4962 | 🔴 нет | — | 🔴 |
| `73:895` | Login (mobile) | 390×1588 | 🔴 нет | — | 🔴 |
| `73:1133` | My courses (mobile) | 390×2967 | 🔴 нет | — | 🔴 |
| `73:1529` | All courses profile (mobile) | 390×3556 | 🔴 нет | — | 🔴 |
| `73:1763` | Course (mobile) | 390×2343 | 🔴 нет | — | 🔴 |
| `73:2117` | VideoCourse (mobile) | 390×2674 | 🔴 нет | — | 🔴 |
| `73:2543` | change profile (mobile) | 390×2133 | 🔴 нет | — | 🔴 |
| `74:2` | bonus (mobile) | 390×4304 | 🔴 нет | — | 🔴 |
| `74:355` | Homework circle (mobile) | 390×1567 | 🔴 нет | — | 🔴 |

---

## Дополнительные шаблоны в проекте, которым нет фрейма в Figma

| Шаблон | LOC | Комментарий |
|---|---|---|
| `base.html` | 30 | layout — ок, общий |
| `admin_panel_base.html` | 50 | layout админки |
| `partials/_header.html`, `_footer.html` | — | проверить отдельно |
| `checkout.html` | 50 | оплаты в Figma нет — скорее всего разработали без макета |
| `product_detail.html` | 27 | страница продукта — макета нет |
| `shop.html` | 29 | магазин — макета нет |
| `password_reset*.html` (4 шт) | ~64 | формы сброса пароля — макетов нет, можно собрать из UI kit |
| `static_pages/` | — | политики/оферты — стандартные |
| `registration/` | — | системные шаблоны Django |

---

## Что показал аудит (выводы)

1. **`all_courses_profile.html` пустая** — критический пробел, фрейм в Figma 2827px высотой.
2. **Адаптив вообще не делался** — 10 мобильных фреймов и ни одного PNG-выгруза, в `main.css` стоит проверить media-queries.
3. **6 разных админ-фреймов «change profile»** — нужно разобрать, что это за экраны, и решить: верстать свою админку или ограничиться Django admin.
4. **UI Kit (74:604) есть** — это золотая жила: оттуда вытащить токены, компоненты, иконки. Сделать `/_styleguide/`.
5. **Все desktop-шаблоны короче 200 строк** при фреймах 1500–6400px — недовёрстка в среднем 50–70%.
6. **Шаблоны checkout/shop/product_detail сделаны без макета** — либо запросить макет, либо оформить в стиле UI Kit.

---

## Следующий шаг (Фаза 1)

1. Открыть UI Kit `74:604` через MCP → достать токены (цвета, шрифты, радиусы, тени).
2. Выгрузить иконки и иллюстрации через `download_figma_images`.
3. Переписать `main.css` на CSS-переменные.
