from django.contrib import admin
from .models import DepartmentBudget, BudgetTransaction, BudgetWarning


class DepartmentBudgetAdmin(admin.ModelAdmin):
    """
    部门年度预算管理界面
    """
    list_display = ('department', 'category', 'year', 'total_amount', 'used_amount', 
                    'reserved_amount', 'get_available_amount', 'get_usage_percentage', 
                    'is_warning', 'is_over_budget', 'status', 'created_by')
    list_filter = ('year', 'status', 'department', 'category')
    search_fields = ('department__name', 'department__code', 'category__name', 'description')
    ordering = ('-year', 'department__code')
    readonly_fields = ('created_at', 'updated_at', 'approved_at')
    
    fieldsets = (
        (None, {'fields': ('department', 'category', 'year')}),
        ('金额信息', {'fields': ('total_amount', 'used_amount', 'reserved_amount', 'warning_threshold')}),
        ('详细信息', {'fields': ('description',)}),
        ('状态信息', {'fields': ('status', 'created_by', 'approved_by', 'approved_at')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )
    
    def get_available_amount(self, obj):
        return obj.get_available_amount()
    get_available_amount.short_description = '可用金额'
    
    def get_usage_percentage(self, obj):
        return f"{obj.get_usage_percentage():.2f}%"
    get_usage_percentage.short_description = '使用百分比'
    
    def is_warning(self, obj):
        return obj.is_warning()
    is_warning.short_description = '是否预警'
    is_warning.boolean = True
    
    def is_over_budget(self, obj):
        return obj.is_over_budget()
    is_over_budget.short_description = '是否超支'
    is_over_budget.boolean = True


class BudgetTransactionAdmin(admin.ModelAdmin):
    """
    预算变动记录管理界面
    """
    list_display = ('budget', 'transaction_type', 'amount', 'before_amount', 'after_amount', 
                    'operator', 'created_at')
    list_filter = ('transaction_type', 'created_at')
    search_fields = ('budget__department__name', 'budget__department__code', 'reference_no', 'operator__username')
    ordering = ('-created_at',)
    readonly_fields = ('created_at',)
    
    fieldsets = (
        (None, {'fields': ('budget', 'transaction_type', 'amount')}),
        ('变动信息', {'fields': ('before_amount', 'after_amount')}),
        ('关联信息', {'fields': ('reference_type', 'reference_id', 'reference_no')}),
        ('操作信息', {'fields': ('operator', 'remark')}),
        ('时间信息', {'fields': ('created_at',)}),
    )


class BudgetWarningAdmin(admin.ModelAdmin):
    """
    预算预警记录管理界面
    """
    list_display = ('budget', 'level', 'message', 'usage_percentage', 'is_resolved', 
                    'resolved_by', 'resolved_at', 'created_at')
    list_filter = ('level', 'is_resolved', 'created_at')
    search_fields = ('budget__department__name', 'budget__department__code', 'message')
    ordering = ('-created_at', '-level')
    readonly_fields = ('created_at', 'resolved_at')
    
    fieldsets = (
        (None, {'fields': ('budget', 'level', 'message', 'usage_percentage')}),
        ('处理信息', {'fields': ('is_resolved', 'resolved_by', 'resolved_at', 'resolved_remark')}),
        ('时间信息', {'fields': ('created_at',)}),
    )


admin.site.register(DepartmentBudget, DepartmentBudgetAdmin)
admin.site.register(BudgetTransaction, BudgetTransactionAdmin)
admin.site.register(BudgetWarning, BudgetWarningAdmin)
