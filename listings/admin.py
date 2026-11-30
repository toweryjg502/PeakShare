from django.contrib import admin

from .models import Category, Item, ItemPhoto
from .templatetags.height_format import feet_inches


class ItemPhotoInline(admin.TabularInline):
    model = ItemPhoto
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'category', 'daily_price', 'is_active')
    list_filter = ('category', 'condition', 'is_active')
    search_fields = ('title', 'owner__username')
    inlines = [ItemPhotoInline]
    exclude = ('rider_height_min_cm', 'rider_height_max_cm')
    readonly_fields = ('recommended_rider_height',)

    @admin.display(description='Estimated rider height')
    def recommended_rider_height(self, obj):
        if obj is None:
            return '—'
        if not obj.rider_height_min_cm and not obj.rider_height_max_cm:
            return '—'
        return f'{feet_inches(obj.rider_height_min_cm)}–{feet_inches(obj.rider_height_max_cm)}'
