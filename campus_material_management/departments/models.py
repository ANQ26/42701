from django.db import models
from django.conf import settings


class Department(models.Model):
    """
    部门模型，用于管理校园中的各个院系和部门
    """
    DEPT_TYPES = (
        ('ACADEMIC', '教学院系'),
        ('ADMIN', '行政部门'),
        ('SUPPORT', '后勤服务'),
        ('RESEARCH', '科研机构'),
        ('OTHER', '其他'),
    )
    
    code = models.CharField(max_length=20, unique=True, verbose_name='部门代码')
    name = models.CharField(max_length=100, verbose_name='部门名称')
    type = models.CharField(max_length=20, choices=DEPT_TYPES, default='ACADEMIC', verbose_name='部门类型')
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, 
                                related_name='children', verbose_name='上级部门')
    manager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='managed_departments', verbose_name='部门负责人')
    description = models.TextField(blank=True, verbose_name='部门描述')
    address = models.CharField(max_length=200, blank=True, verbose_name='办公地址')
    contact_phone = models.CharField(max_length=20, blank=True, verbose_name='联系电话')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '部门'
        verbose_name_plural = '部门管理'
        ordering = ['code']
    
    def __str__(self):
        return f"{self.code} - {self.name}"
    
    def get_full_path(self):
        """
        获取部门的完整路径（包含上级部门）
        """
        path = [self.name]
        current = self.parent
        while current:
            path.insert(0, current.name)
            current = current.parent
        return ' > '.join(path)
    
    def get_all_children(self):
        """
        获取所有子部门（包括嵌套子部门）
        """
        children = list(self.children.all())
        for child in self.children.all():
            children.extend(child.get_all_children())
        return children
    
    def get_member_count(self):
        """
        获取部门成员数量
        """
        return self.members.count()
