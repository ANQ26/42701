from django.contrib import admin
from .models import (
    MaintenancePlan, MaintenanceTask,
    ReplacementPlan, ReplacementTask,
    MaterialUsageRecord,
)


class MaintenancePlanAdmin(admin.ModelAdmin):
    """
    维保计划管理界面
    """
    list_display = ('plan_no', 'name', 'type', 'category', 'material', 'department', 
                    'cycle_value', 'cycle_unit', 'warning_days', 'status', 'created_by')
    list_filter = ('type', 'status', 'cycle_unit', 'department', 'category')
    search_fields = ('plan_no', 'name', 'description', 'required_skills')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('plan_no', 'name', 'type', 'description')}),
        ('适用范围', {'fields': ('category', 'material', 'department', 'location')}),
        ('周期配置', {'fields': ('cycle_value', 'cycle_unit', 'warning_days')}),
        ('资源配置', {'fields': ('required_skills', 'estimated_duration', 'estimated_cost')}),
        ('时间与状态', {'fields': ('start_date', 'end_date', 'status', 'created_by', 'responsible_person')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class MaintenanceTaskAdmin(admin.ModelAdmin):
    """
    维保任务管理界面
    """
    list_display = ('task_no', 'plan', 'title', 'material', 'location', 'planned_date', 
                    'deadline_date', 'priority', 'status', 'assigned_to')
    list_filter = ('status', 'priority', 'planned_date', 'location')
    search_fields = ('task_no', 'title', 'description', 'result', 'issues_found')
    ordering = ('-planned_date', '-priority')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('task_no', 'plan', 'title', 'description')}),
        ('物资信息', {'fields': ('material', 'location')}),
        ('时间信息', {'fields': ('planned_date', 'deadline_date', 'actual_date')}),
        ('状态信息', {'fields': ('priority', 'status', 'assigned_to', 'completed_by')}),
        ('执行信息', {'fields': ('estimated_duration', 'actual_duration', 'actual_cost')}),
        ('结果信息', {'fields': ('result', 'issues_found', 'next_maintenance_date')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class ReplacementPlanAdmin(admin.ModelAdmin):
    """
    定期更换计划管理界面
    """
    list_display = ('plan_no', 'name', 'category', 'material', 'cycle_value', 'cycle_unit', 
                    'warning_days', 'replacement_material', 'status', 'created_by')
    list_filter = ('status', 'cycle_unit', 'category')
    search_fields = ('plan_no', 'name', 'description')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('plan_no', 'name', 'description')}),
        ('适用范围', {'fields': ('category', 'material')}),
        ('周期配置', {'fields': ('cycle_value', 'cycle_unit', 'warning_days')}),
        ('更换配置', {'fields': ('replacement_material', 'estimated_cost')}),
        ('时间与状态', {'fields': ('start_date', 'end_date', 'status', 'created_by', 'responsible_person')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class ReplacementTaskAdmin(admin.ModelAdmin):
    """
    更换任务管理界面
    """
    list_display = ('task_no', 'plan', 'title', 'old_material', 'old_location', 
                    'new_material', 'planned_date', 'priority', 'status', 'assigned_to')
    list_filter = ('status', 'priority', 'planned_date', 'old_location')
    search_fields = ('task_no', 'title', 'description', 'result', 'old_material_disposal')
    ordering = ('-planned_date', '-priority')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('task_no', 'plan', 'title', 'description')}),
        ('旧物资信息', {'fields': ('old_material', 'old_location', 'old_quantity')}),
        ('新物资信息', {'fields': ('new_material', 'new_location', 'new_quantity')}),
        ('时间信息', {'fields': ('planned_date', 'deadline_date', 'actual_date')}),
        ('状态信息', {'fields': ('priority', 'status', 'assigned_to', 'completed_by')}),
        ('费用信息', {'fields': ('estimated_cost', 'actual_cost')}),
        ('结果信息', {'fields': ('old_material_disposal', 'result', 'next_replacement_date')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class MaterialUsageRecordAdmin(admin.ModelAdmin):
    """
    物资使用记录管理界面
    """
    list_display = ('material', 'location', 'user', 'department', 'usage_type', 
                    'usage_count', 'usage_hours', 'start_time', 'end_time')
    list_filter = ('usage_type', 'condition_before', 'condition_after', 'start_time')
    search_fields = ('material__code', 'material__name', 'user__username', 'issues_found', 'remark')
    ordering = ('-start_time',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('material', 'location', 'user', 'department', 'usage_type')}),
        ('使用信息', {'fields': ('usage_count', 'usage_hours', 'start_time', 'end_time')}),
        ('状态信息', {'fields': ('condition_before', 'condition_after')}),
        ('备注信息', {'fields': ('issues_found', 'remark')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


admin.site.register(MaintenancePlan, MaintenancePlanAdmin)
admin.site.register(MaintenanceTask, MaintenanceTaskAdmin)
admin.site.register(ReplacementPlan, ReplacementPlanAdmin)
admin.site.register(ReplacementTask, ReplacementTaskAdmin)
admin.site.register(MaterialUsageRecord, MaterialUsageRecordAdmin)
