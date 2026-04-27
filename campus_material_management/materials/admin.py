from django.contrib import admin
from .models import MaterialCategory, Material


class MaterialCategoryAdmin(admin.ModelAdmin):
    """
    物资分类管理界面
    """
    list_display = ('code', 'name', 'type', 'parent', 'is_active')
    list_filter = ('type', 'is_active', 'parent')
    search_fields = ('code', 'name', 'description')
    ordering = ('code',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('code', 'name', 'type', 'parent')}),
        ('详细信息', {'fields': ('description',)}),
        ('状态', {'fields': ('is_active',)}),
        ('时间信息', {'fields': ('created_at', 'updated_at')}),
    )


class MaterialAdmin(admin.ModelAdmin):
    """
    物资管理界面
    """
    list_display = ('code', 'name', 'category', 'specification', 'unit', 'unit_price', 
                    'get_total_stock', 'min_stock', 'max_stock', 'status', 'is_low_stock')
    list_filter = ('category', 'status', 'is_consumable', 'is_asset', 'brand', 'supplier')
    search_fields = ('code', 'name', 'specification', 'brand', 'supplier')
    ordering = ('code',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('code', 'name', 'category', 'specification', 'unit', 'unit_price')}),
        ('详细信息', {'fields': ('description', 'image', 'brand', 'supplier')}),
        ('库存信息', {'fields': ('min_stock', 'max_stock')}),
        ('资产信息', {'fields': ('is_consumable', 'is_asset', 'warranty_period', 'lifespan')}),
        ('状态', {'fields': ('status',)}),
        ('时间信息', {'fields': ('created_at', 'updated_at')}),
    )
    
    def get_total_stock(self, obj):
        return obj.get_total_stock()
    get_total_stock.short_description = '总库存'
    
    def is_low_stock(self, obj):
        return obj.is_low_stock()
    is_low_stock.short_description = '库存不足'
    is_low_stock.boolean = True


admin.site.register(MaterialCategory, MaterialCategoryAdmin)
admin.site.register(Material, MaterialAdmin)
