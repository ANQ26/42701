from django.contrib import admin
from .models import Department


class DepartmentAdmin(admin.ModelAdmin):
    """
    部门管理界面
    """
    list_display = ('code', 'name', 'type', 'parent', 'manager', 'is_active', 'get_member_count')
    list_filter = ('type', 'is_active', 'parent')
    search_fields = ('code', 'name', 'description')
    ordering = ('code',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('code', 'name', 'type', 'parent', 'manager')}),
        ('详细信息', {'fields': ('description', 'address', 'contact_phone')}),
        ('状态', {'fields': ('is_active',)}),
        ('时间信息', {'fields': ('created_at', 'updated_at')}),
    )
    
    def get_member_count(self, obj):
        return obj.get_member_count()
    get_member_count.short_description = '成员数量'


admin.site.register(Department, DepartmentAdmin)
