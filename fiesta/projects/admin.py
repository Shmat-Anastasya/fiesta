from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import (
    Booking,
    Conversation,
    Favorite,
    Message,
    Project,
    Review,
    ReviewPhoto,
    RoleCandidate,
    SavedTeam,
    SavedTeamMember,
)


@admin.register(Project)
class ProjectAdmin(ModelAdmin):
    list_display = ("title", "owner", "event_type", "event_date", "status")
    list_filter = ("status", "event_type")
    search_fields = ("title",)


@admin.register(RoleCandidate)
class RoleCandidateAdmin(ModelAdmin):
    list_display = ("project", "role_title", "specialist", "status", "sort_order")
    list_filter = ("status", "category")
    search_fields = ("role_title",)


@admin.register(SavedTeam)
class SavedTeamAdmin(ModelAdmin):
    list_display = ("title", "owner", "created_at")
    search_fields = ("title",)


@admin.register(SavedTeamMember)
class SavedTeamMemberAdmin(ModelAdmin):
    list_display = ("team", "role_title", "specialist", "sort_order")
    search_fields = ("role_title",)


@admin.register(Favorite)
class FavoriteAdmin(ModelAdmin):
    list_display = ("customer", "specialist", "created_at")


@admin.register(Booking)
class BookingAdmin(ModelAdmin):
    list_display = ("customer", "specialist", "service", "date", "status", "created_at")
    list_filter = ("status",)


@admin.register(Conversation)
class ConversationAdmin(ModelAdmin):
    list_display = ("client", "specialist", "project", "created_at")


@admin.register(Message)
class MessageAdmin(ModelAdmin):
    list_display = ("conversation", "sender", "kind", "created_at", "read_at")
    list_filter = ("kind",)


class ReviewPhotoInline(TabularInline):
    model = ReviewPhoto
    extra = 0


@admin.register(Review)
class ReviewAdmin(ModelAdmin):
    list_display = ("author", "specialist", "project", "rating", "is_hidden", "created_at")
    list_filter = ("is_hidden", "rating")
    search_fields = ("text", "reply")
    inlines = [ReviewPhotoInline]
