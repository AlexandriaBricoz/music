from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy
from django.views.generic import TemplateView

from . import views

urlpatterns = [
    path("", views.landing, name="landing"),
    path("p/<str:slug>/", views.landing, name="landing_page"),
    path("courses/", views.all_courses, name="all_courses"),
    path("product/<str:slug>/", views.product_detail, name="product_detail"),

    # Покупка за деньги
    path("checkout/<str:slug>/", views.checkout, name="checkout"),
    path("checkout/<str:slug>/pay/", views.checkout_pay, name="checkout_pay"),
    path("checkout/<int:order_id>/success/", views.checkout_success, name="checkout_success"),
    path("checkout/<int:order_id>/fail/", views.checkout_fail, name="checkout_fail"),
    # Webhook от T-Kassa (без CSRF)
    path("pay/tbank/notify/", views.tbank_notify, name="tbank_notify"),

    # Согласие на cookies (152-ФЗ)
    path("consent/cookie/", views.cookie_consent, name="cookie_consent"),

    # Auth
    path("login/", views.StyledLoginView.as_view(), name="login"),
    path("login-admin/", views.StyledAdminLoginView.as_view(), name="login_admin"),
    path("logout/", views.StyledLogoutView.as_view(), name="logout"),

    # Восстановление пароля (стандартный Django flow)
    path("password-reset/", auth_views.PasswordResetView.as_view(
        template_name="password_reset.html",
        success_url=reverse_lazy("password_reset_done"),
        email_template_name="password_reset_email.txt",
        subject_template_name="password_reset_subject.txt",
    ), name="password_reset"),
    path("password-reset/done/", auth_views.PasswordResetDoneView.as_view(
        template_name="password_reset_done.html",
    ), name="password_reset_done"),
    path("password-reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="password_reset_confirm.html",
        success_url=reverse_lazy("password_reset_complete"),
    ), name="password_reset_confirm"),
    path("password-reset/complete/", auth_views.PasswordResetCompleteView.as_view(
        template_name="password_reset_complete.html",
    ), name="password_reset_complete"),

    # Кабинет ученика
    path("my/", views.my_courses, name="my_courses"),
    path("shop/", views.shop, name="shop"),
    path("course/<int:course_id>/", views.course_detail, name="course_detail"),
    path("lesson/<int:lesson_id>/", views.lesson_detail, name="lesson_detail"),
    path("lesson/<int:lesson_id>/done/", views.mark_lesson_done, name="mark_lesson_done"),
    path("lesson/<int:lesson_id>/comment/", views.add_lesson_comment, name="add_lesson_comment"),
    path("course/<int:course_id>/leave/", views.leave_course, name="leave_course"),

    # Круг ММБ
    path("circle/<int:task_id>/", views.homework_circle, name="homework_circle"),
    path("circle/<int:task_id>/submit/", views.submit_circle, name="submit_circle"),
    path("circle/<int:task_id>/comment/", views.add_circle_comment, name="add_circle_comment"),

    # Бонусы
    path("bonus/", views.bonus, name="bonus"),
    path("buy/circles/<int:product_id>/", views.buy_with_circles, name="buy_with_circles"),

    # Профиль
    path("profile/", views.profile, name="profile"),

    # Админ-страницы на сайте (для staff)
    path("users/", views.users_list, name="users_list"),

    # Новая кастомная админ-панель (/panel/)
    path("panel/",           views.panel_dashboard, name="panel_dashboard"),

    # Пользователи
    path("panel/users/",                  views.panel_users,        name="panel_users"),
    path("panel/users/<int:user_id>/",    views.panel_user_detail,  name="panel_user_detail"),

    # Главы / уроки / материалы — редактирование курса живёт внутри страницы продукта
    path("panel/courses/<int:course_id>/chapters/new/",
         views.panel_chapter_form, name="panel_chapter_new"),
    path("panel/chapters/<int:chapter_id>/edit/",
         views.panel_chapter_form, name="panel_chapter_edit"),
    path("panel/chapters/<int:chapter_id>/lessons/new/",
         views.panel_lesson_form, name="panel_lesson_new"),
    path("panel/lessons/<int:lesson_id>/edit/",
         views.panel_lesson_form, name="panel_lesson_edit"),
    path("panel/lessons/<int:lesson_id>/assets/new/",
         views.panel_asset_form, name="panel_asset_new"),
    path("panel/assets/<int:asset_id>/edit/",
         views.panel_asset_form, name="panel_asset_edit"),

    # Круги
    path("panel/circles/",                  views.panel_circles,      name="panel_circles"),
    path("panel/circles/new/",              views.panel_circle_form,  name="panel_circle_new"),
    path("panel/circles/<int:circle_id>/edit/",
         views.panel_circle_form, name="panel_circle_edit"),
    path("panel/lessons/<int:lesson_id>/circles/new/",
         views.panel_circle_form, name="panel_lesson_circle_new"),

    # Контент (FAQ / Отзывы / Основатели)
    path("panel/content/faq/",                          views.panel_content_faq,           name="panel_content_faq"),
    path("panel/content/faq/new/",                      views.panel_faq_form,              name="panel_faq_new"),
    path("panel/content/faq/<int:item_id>/edit/",       views.panel_faq_form,              name="panel_faq_edit"),
    path("panel/content/testimonials/",                 views.panel_content_testimonials,  name="panel_content_testimonials"),
    path("panel/content/testimonials/new/",             views.panel_review_form,           name="panel_review_new"),
    path("panel/content/testimonials/<int:item_id>/edit/", views.panel_review_form,        name="panel_review_edit"),
    path("panel/content/founders/",                     views.panel_content_founders,      name="panel_content_founders"),
    path("panel/content/founders/new/",                 views.panel_founder_form,          name="panel_founder_new"),
    path("panel/content/founders/<int:item_id>/edit/",  views.panel_founder_form,          name="panel_founder_edit"),

    # Продукты
    path("panel/products/",                              views.panel_products,       name="panel_products"),
    path("panel/products/new/",                          views.panel_product_form,   name="panel_product_new"),
    path("panel/products/<int:product_id>/edit/",        views.panel_product_form,   name="panel_product_edit"),

    # Заказы
    path("panel/orders/",                                views.panel_orders,         name="panel_orders"),

    # Реквизиты ИП (singleton)
    path("panel/settings/",                              views.panel_site_settings,  name="panel_site_settings"),

    # Доска почёта
    path("panel/honors/",                                views.panel_honors,         name="panel_honors"),
    path("panel/honors/new/",                            views.panel_honor_form,     name="panel_honor_new"),
    path("panel/honors/<int:entry_id>/edit/",            views.panel_honor_form,     name="panel_honor_edit"),

    # Слоги задания-круга
    path("panel/circles/<int:task_id>/syllables/new/",   views.panel_syllable_form,  name="panel_syllable_new"),
    path("panel/syllables/<int:syllable_id>/edit/",      views.panel_syllable_form,  name="panel_syllable_edit"),

    # Кольца задания-круга
    path("panel/circles/<int:task_id>/rings/new/",       views.panel_ring_form,      name="panel_ring_new"),
    path("panel/rings/<int:ring_id>/edit/",              views.panel_ring_form,      name="panel_ring_edit"),
    path("panel/rings/<int:ring_id>/sounds/new/",        views.panel_ring_sound_form, name="panel_ring_sound_new"),
    path("panel/ring-sounds/<int:sound_id>/edit/",       views.panel_ring_sound_form, name="panel_ring_sound_edit"),

    # Глобальные слоги
    path("panel/syllables/",                             views.panel_syllables_global,      name="panel_syllables_global"),
    path("panel/syllables/new/",                         views.panel_syllable_global_form,  name="panel_syllable_global_new"),
    path("panel/syllables/<int:item_id>/edit/",          views.panel_syllable_global_form,  name="panel_syllable_global_edit"),

    # Мелодии для круга на главной
    path("panel/songs/",                                 views.panel_songs,        name="panel_songs"),
    path("panel/songs/new/",                             views.panel_song_form,    name="panel_song_new"),
    path("panel/songs/<int:song_id>/edit/",              views.panel_song_form,    name="panel_song_edit"),

    # Конструктор лендинга
    path("panel/pages/",                                 views.panel_pages,        name="panel_pages"),
    path("panel/pages/new/",                             views.panel_page_form,    name="panel_page_new"),
    path("panel/pages/<int:page_id>/",                   views.panel_page_detail,  name="panel_page_detail"),
    path("panel/pages/<int:page_id>/edit/",              views.panel_page_form,    name="panel_page_edit"),
    path("panel/pages/<int:page_id>/blocks/new/",        views.panel_block_form,   name="panel_block_new"),
    path("panel/pages/<int:page_id>/seed-blocks/",       views.panel_page_seed_blocks, name="panel_page_seed_blocks"),
    path("panel/products/<int:product_id>/attach-landing/", views.panel_product_attach_landing, name="panel_product_attach_landing"),
    path("panel/blocks/<int:block_id>/edit/",            views.panel_block_form,   name="panel_block_edit"),
    path("panel/blocks/<int:block_id>/move/",            views.panel_block_move,   name="panel_block_move"),
    path("panel/blocks/<int:block_id>/items/new/",       views.panel_block_item_form, name="panel_block_item_new"),
    path("panel/blockitems/<int:item_id>/edit/",         views.panel_block_item_form, name="panel_block_item_edit"),

    # Удаление (универсальное)
    path("panel/<str:model_name>/<int:pk>/delete/", views.panel_delete, name="panel_delete"),

    # Статические страницы
    path("agreement/", TemplateView.as_view(template_name="static_pages/agreement.html"),
         name="agreement"),
    path("offer/", TemplateView.as_view(template_name="static_pages/offer.html"),
         name="offer"),
    path("privacy/", TemplateView.as_view(template_name="static_pages/privacy.html"),
         name="privacy"),
    path("consent-personal-data/",
         TemplateView.as_view(template_name="static_pages/consent_personal_data.html"),
         name="consent_personal_data"),

    # Styleguide (dev tool) — UI Kit на странице, для визуальной проверки.
    path("_styleguide/", TemplateView.as_view(template_name="styleguide.html"),
         name="styleguide"),
]
