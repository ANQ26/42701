from django.contrib import admin
from .models import MaterialCategory, Material, Equipment, EquipmentStatusHistory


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
                    'get_total_stock', 'get_equipment_count', 'min_stock', 'max_stock', 'status', 'is_low_stock')
    list_filter = ('category', 'status', 'is_consumable', 'is_asset', 'requires_serial', 'brand', 'supplier')
    search_fields = ('code', 'name', 'specification', 'brand', 'supplier', 'model')
    ordering = ('code',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('code', 'name', 'category', 'specification', 'unit', 'unit_price')}),
        ('详细信息', {'fields': ('description', 'image', 'brand', 'model', 'supplier', 'supplier_contact', 'supplier_phone')}),
        ('库存信息', {'fields': ('min_stock', 'max_stock')}),
        ('资产信息', {'fields': ('is_consumable', 'is_asset', 'requires_serial', 'warranty_period', 'lifespan')}),
        ('状态', {'fields': ('status',)}),
        ('时间信息', {'fields': ('created_at', 'updated_at')}),
    )
    
    def get_total_stock(self, obj):
        return obj.get_total_stock()
    get_total_stock.short_description = '总库存'
    
    def get_equipment_count(self, obj):
        return obj.get_equipment_count()
    get_equipment_count.short_description = '设备数量'
    
    def is_low_stock(self, obj):
        return obj.is_low_stock()
    is_low_stock.short_description = '库存不足'
    is_low_stock.boolean = True


class EquipmentStatusHistoryInline(admin.TabularInline):
    model = EquipmentStatusHistory
    extra = 0
    fields = ('from_status', 'to_status', 'from_condition', 'to_condition', 'operator', 'reason', 'created_at')
    readonly_fields = ('created_at',)


class EquipmentAdmin(admin.ModelAdmin):
    """
    设备管理界面
    """
    list_display = ('asset_no', 'name', 'material', 'serial_number', 'status', 'condition',
                    'location', 'classroom', 'department', 'manager', 'net_value', 'created_at')
    list_filter = ('status', 'condition', 'material', 'department', 'classroom', 'manager')
    search_fields = ('asset_no', 'name', 'serial_number', 'material__name', 'material__code')
    ordering = ('-created_at', 'asset_no')
    readonly_fields = ('created_at', 'updated_at', 'net_value')
    inlines = [EquipmentStatusHistoryInline]
    
    fieldsets = (
        (None, {'fields': ('asset_no', 'material', 'name', 'specification', 'serial_number')}),
        ('采购信息', {'fields': ('purchase_date', 'purchase_order', 'original_value', 'residual_value')}),
        ('折旧信息', {'fields': ('accumulated_depreciation', 'net_value')}),
        ('位置信息', {'fields': ('location', 'classroom', 'department', 'manager')}),
        ('状态信息', {'fields': ('status', 'condition')}),
        ('保修与寿命', {'fields': ('warranty_expiry_date', 'lifespan_months')}),
        ('使用统计', {'fields': ('usage_count', 'usage_hours', 'repair_count', 
                                  'last_repair_date', 'last_maintenance_date', 'next_maintenance_date')}),
        ('分配信息', {'fields': ('allocation',)}),
        ('备注', {'fields': ('remark',)}),
        ('时间信息', {'fields': ('created_at', 'updated_at')}),
    )


class EquipmentStatusHistoryAdmin(admin.ModelAdmin):
    """
    设备状态历史管理界面
    """
    list_display = ('equipment', 'from_status', 'to_status', 'operator', 'reason', 'created_at')
    list_filter = ('from_status', 'to_status', 'from_condition', 'to_condition', 'created_at')
    search_fields = ('equipment__asset_no', 'equipment__name', 'reason', 'remark')
    ordering = ('-created_at',)
    readonly_fields = ('created_at',)
    
    fieldsets = (
        (None, {'fields': ('equipment', 'from_status', 'to_status', 'from_condition', 'to_condition')}),
        ('操作信息', {'fields': ('operator', 'reason', 'remark')}),
        ('关联信息', {'fields': ('reference_type', 'reference_id', 'reference_no')}),
        ('时间信息', {'fields': ('created_at',)}),
    )


admin.site.register(MaterialCategory, MaterialCategoryAdmin)
admin.site.register(Material, MaterialAdmin)
admin.site.register(Equipment, EquipmentAdmin)
admin.site.register(EquipmentStatusHistory, EquipmentStatusHistoryAdmin)
