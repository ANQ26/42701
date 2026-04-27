from django.contrib import admin
from .models import Department, Building, Classroom


class BuildingAdmin(admin.ModelAdmin):
    """
    教学楼管理界面
    """
    list_display = ('code', 'name', 'department', 'floors', 'get_classroom_count', 'is_active')
    list_filter = ('is_active', 'department')
    search_fields = ('code', 'name', 'description')
    ordering = ('code',)
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('code', 'name', 'department')}),
        ('详细信息', {'fields': ('floors', 'description', 'address')}),
        ('状态', {'fields': ('is_active',)}),
        ('时间信息', {'fields': ('created_at', 'updated_at')}),
    )
    
    def get_classroom_count(self, obj):
        return obj.get_classroom_count()
    get_classroom_count.short_description = '教室数量'


class ClassroomAdmin(admin.ModelAdmin):
    """
    教室管理界面
    """
    list_display = ('code', 'name', 'building', 'floor', 'type', 'capacity', 'equipment_level', 'manager', 'is_active')
    list_filter = ('type', 'equipment_level', 'is_active', 'building', 'department')
    search_fields = ('code', 'name', 'description')
    ordering = ('building__code', 'floor', 'code')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('code', 'name', 'building', 'floor', 'department', 'manager')}),
        ('详细信息', {'fields': ('type', 'equipment_level', 'capacity', 'area', 'description')}),
        ('状态', {'fields': ('is_active',)}),
        ('时间信息', {'fields': ('created_at', 'updated_at')}),
    )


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
admin.site.register(Building, BuildingAdmin)
admin.site.register(Classroom, ClassroomAdmin)
