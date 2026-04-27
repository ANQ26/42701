from django.contrib import admin
from .models import StorageLocation, InventoryRecord, InventoryTransaction
from .check_models import InventoryCheckPlan, InventoryCheckRecord, InventoryAdjustment, InventoryFlowTrace


class StorageLocationAdmin(admin.ModelAdmin):
    """
    库存位置管理界面
    """
    list_display = ('code', 'name', 'type', 'parent', 'department', 'manager', 'capacity', 'is_active')
    list_filter = ('type', 'is_active', 'department', 'parent')
    search_fields = ('code', 'name', 'description')
    ordering = ('code',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('code', 'name', 'type', 'parent', 'department', 'manager')}),
        ('详细信息', {'fields': ('description', 'capacity')}),
        ('状态', {'fields': ('is_active',)}),
        ('时间信息', {'fields': ('created_at', 'updated_at')}),
    )


class InventoryRecordAdmin(admin.ModelAdmin):
    """
    库存记录管理界面
    """
    list_display = ('material', 'location', 'quantity', 'min_stock', 'max_stock', 
                    'is_low_stock', 'last_counted_at', 'last_counted_by')
    list_filter = ('location', 'material__category')
    search_fields = ('material__code', 'material__name', 'location__code', 'location__name')
    ordering = ('material__code', 'location__code')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('material', 'location', 'quantity')}),
        ('库存阈值', {'fields': ('min_stock', 'max_stock')}),
        ('盘点信息', {'fields': ('last_counted_at', 'last_counted_by')}),
        ('时间信息', {'fields': ('created_at', 'updated_at')}),
    )
    
    def is_low_stock(self, obj):
        return obj.is_low_stock()
    is_low_stock.short_description = '库存不足'
    is_low_stock.boolean = True


class InventoryTransactionAdmin(admin.ModelAdmin):
    """
    库存变动记录管理界面
    """
    list_display = ('transaction_type', 'material', 'location', 'quantity', 'unit_price', 
                    'total_amount', 'operator', 'department', 'created_at')
    list_filter = ('transaction_type', 'department', 'location', 'created_at')
    search_fields = ('material__code', 'material__name', 'reference_no', 'operator__username')
    ordering = ('-created_at',)
    readonly_fields = ('created_at',)
    
    fieldsets = (
        (None, {'fields': ('transaction_type', 'material', 'location', 'quantity')}),
        ('金额信息', {'fields': ('unit_price', 'total_amount', 'before_quantity', 'after_quantity')}),
        ('关联信息', {'fields': ('reference_type', 'reference_id', 'reference_no')}),
        ('操作信息', {'fields': ('operator', 'department', 'remark')}),
        ('时间信息', {'fields': ('created_at',)}),
    )


class InventoryCheckPlanAdmin(admin.ModelAdmin):
    """
    盘点计划管理界面
    """
    list_display = ('plan_no', 'name', 'check_type', 'department', 'location', 
                    'planned_date', 'deadline_date', 'status', 'created_by')
    list_filter = ('check_type', 'status', 'department', 'planned_date')
    search_fields = ('plan_no', 'name', 'description')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('plan_no', 'name', 'check_type')}),
        ('范围信息', {'fields': ('department', 'location', 'category')}),
        ('时间信息', {'fields': ('planned_date', 'deadline_date', 'started_at', 'completed_at')}),
        ('详细信息', {'fields': ('description',)}),
        ('状态与负责人', {'fields': ('status', 'created_by', 'responsible_person')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class InventoryCheckRecordAdmin(admin.ModelAdmin):
    """
    盘点记录管理界面
    """
    list_display = ('plan', 'material', 'location', 'expected_quantity', 'actual_quantity', 
                    'difference', 'difference_amount', 'status', 'checker', 'checked_at')
    list_filter = ('status', 'plan', 'location')
    search_fields = ('material__code', 'material__name', 'plan__plan_no', 'plan__name')
    ordering = ('plan', 'material__code', 'location__code')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('plan', 'material', 'location', 'unit_price')}),
        ('数量信息', {'fields': ('expected_quantity', 'actual_quantity', 'difference', 'difference_amount')}),
        ('状态信息', {'fields': ('status', 'checker', 'checked_at', 'remark')}),
        ('确认信息', {'fields': ('confirmed_by', 'confirmed_at')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class InventoryAdjustmentAdmin(admin.ModelAdmin):
    """
    库存调整管理界面
    """
    list_display = ('adjustment_no', 'adjustment_type', 'material', 'location', 
                    'quantity', 'total_amount', 'status', 'created_by', 'created_at')
    list_filter = ('adjustment_type', 'status', 'location', 'created_at')
    search_fields = ('adjustment_no', 'material__code', 'material__name', 'reason')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('adjustment_no', 'adjustment_type', 'material', 'location')}),
        ('关联信息', {'fields': ('check_record', 'check_plan')}),
        ('数量金额', {'fields': ('quantity', 'unit_price', 'total_amount')}),
        ('原因与状态', {'fields': ('reason', 'status')}),
        ('操作信息', {'fields': ('created_by', 'approved_by', 'executed_by', 'executed_at')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class InventoryFlowTraceAdmin(admin.ModelAdmin):
    """
    库存流向追踪管理界面
    """
    list_display = ('material', 'flow_type', 'quantity', 'from_location', 'to_location', 
                    'from_department', 'to_department', 'operator', 'created_at')
    list_filter = ('flow_type', 'from_department', 'to_department', 'created_at')
    search_fields = ('material__code', 'material__name', 'reference_no', 'operator__username')
    ordering = ('-created_at',)
    readonly_fields = ('created_at',)
    
    fieldsets = (
        (None, {'fields': ('material', 'flow_type', 'quantity', 'unit_price', 'total_amount')}),
        ('位置信息', {'fields': ('from_location', 'to_location')}),
        ('部门信息', {'fields': ('from_department', 'to_department')}),
        ('库存变化', {'fields': ('before_quantity', 'after_quantity')}),
        ('关联信息', {'fields': ('reference_type', 'reference_id', 'reference_no')}),
        ('操作信息', {'fields': ('operator', 'remark')}),
        ('时间信息', {'fields': ('created_at',)}),
    )


admin.site.register(StorageLocation, StorageLocationAdmin)
admin.site.register(InventoryRecord, InventoryRecordAdmin)
admin.site.register(InventoryTransaction, InventoryTransactionAdmin)
admin.site.register(InventoryCheckPlan, InventoryCheckPlanAdmin)
admin.site.register(InventoryCheckRecord, InventoryCheckRecordAdmin)
admin.site.register(InventoryAdjustment, InventoryAdjustmentAdmin)
admin.site.register(InventoryFlowTrace, InventoryFlowTraceAdmin)
