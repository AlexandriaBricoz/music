from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import (
    Chapter,
    CircleSubmission,
    CircleSyllable,
    CircleTask,
    Course,
    Enrollment,
    FAQ,
    Founder,
    HonorBoardEntry,
    Landing,
    LandingBlock,
    Lesson,
    LessonAsset,
    LessonProgress,
    Order,
    Product,
    SiteSettings,
    Testimonial,
    User,
)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("Профиль ученика", {
            "fields": ("patronymic", "avatar", "phone", "bio", "golden_circles", "level", "is_student"),
        }),
    )
    list_display = ("username", "full_name", "email", "golden_circles", "level", "is_student", "is_staff")
    list_filter = DjangoUserAdmin.list_filter + ("is_student",)
    search_fields = ("username", "first_name", "last_name", "email", "phone")


class LandingBlockInline(admin.TabularInline):
    model = LandingBlock
    extra = 1


@admin.register(Landing)
class LandingAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "is_home", "is_published", "updated_at")
    list_filter = ("is_home", "is_published")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [LandingBlockInline]


class ChapterInline(admin.TabularInline):
    model = Chapter
    extra = 1


class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 1
    fields = ("order", "title", "video_url", "duration_seconds")


class LessonAssetInline(admin.TabularInline):
    model = LessonAsset
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "title", "price_rub", "price_circles", "buyable_with_circles",
        "reward_circles", "is_in_bonus_program", "is_active",
    )
    list_filter = ("is_active", "is_in_bonus_program", "buyable_with_circles")
    search_fields = ("title", "slug", "short_description")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("__str__", "author_name", "total_minutes")
    search_fields = ("product__title", "author_name")
    inlines = [ChapterInline]


@admin.register(Chapter)
class ChapterAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "order")
    list_filter = ("course",)
    inlines = [LessonInline]


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "chapter", "order", "duration_seconds")
    list_filter = ("chapter__course",)
    search_fields = ("title",)
    inlines = [LessonAssetInline]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "product", "payment", "amount_rub", "amount_circles", "status", "created_at")
    list_filter = ("status", "payment")
    search_fields = ("user__username", "product__title")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("user", "course", "created_at")
    list_filter = ("course",)
    search_fields = ("user__username",)


@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):
    list_display = ("user", "lesson", "is_completed", "updated_at")
    list_filter = ("is_completed",)
    search_fields = ("user__username", "lesson__title")


class CircleSyllableInline(admin.TabularInline):
    model = CircleSyllable
    extra = 0


@admin.register(CircleTask)
class CircleTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "play_sounds")
    list_filter = ("play_sounds",)
    filter_horizontal = ("lessons",)
    inlines = [CircleSyllableInline]


@admin.register(CircleSubmission)
class CircleSubmissionAdmin(admin.ModelAdmin):
    list_display = ("user", "task", "is_done", "created_at")
    list_filter = ("is_done",)


@admin.register(HonorBoardEntry)
class HonorAdmin(admin.ModelAdmin):
    list_display = ("rank", "user", "score", "note")
    ordering = ("rank",)


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ("question", "order", "is_visible")
    list_editable = ("order", "is_visible")


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ("author_name", "order", "is_visible")
    list_editable = ("order", "is_visible")


@admin.register(Founder)
class FounderAdmin(admin.ModelAdmin):
    list_display = ("name", "role", "order")
    list_editable = ("order",)


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.site_header = "Матрицы Музыки Белецкого · Админка"
admin.site.site_title = "Матрицы Музыки"
admin.site.index_title = "Управление сайтом"
