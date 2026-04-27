from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser


class CustomUserAdmin(UserAdmin):
    """
    自定义用户管理界面
    """
    list_display = ('username', 'employee_id', 'get_full_name', 'email', 'department', 'role', 'is_active', 'date_joined')
    list_filter = ('role', 'department', 'is_active', 'is_staff', 'gender')
    search_fields = ('username', 'first_name', 'last_name', 'email', 'employee_id', 'phone')
    ordering = ('-date_joined',)
    readonly_fields = ('last_login', 'date_joined')
    
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('个人信息', {'fields': ('first_name', 'last_name', 'gender', 'email', 'phone', 'employee_id', 'position', 'avatar')}),
        ('部门与角色', {'fields': ('department', 'role')}),
        ('权限', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('时间信息', {'fields': ('last_login', 'date_joined')}),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'password1', 'password2', 'department', 'role', 'employee_id'),
        }),
    )
    
    def get_full_name(self, obj):
        return obj.get_full_name()
    get_full_name.short_description = '姓名'
    
    def get_department_name(self, obj):
        return obj.get_department_name()
    get_department_name.short_description = '部门'


admin.site.register(CustomUser, CustomUserAdmin)
