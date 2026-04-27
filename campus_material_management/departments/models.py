from django.db import models
from django.conf import settings


class Building(models.Model):
    """
    教学楼/建筑模型
    """
    code = models.CharField(max_length=20, unique=True, verbose_name='建筑代码')
    name = models.CharField(max_length=100, verbose_name='建筑名称')
    department = models.ForeignKey('Department', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='buildings', verbose_name='所属部门')
    floors = models.IntegerField(default=1, verbose_name='楼层数')
    description = models.TextField(blank=True, verbose_name='建筑描述')
    address = models.CharField(max_length=200, blank=True, verbose_name='地址')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '教学楼'
        verbose_name_plural = '教学楼管理'
        ordering = ['code']
    
    def __str__(self):
        return f"{self.code} - {self.name}"
    
    def get_classroom_count(self):
        return self.classrooms.count()


class Classroom(models.Model):
    """
    教室模型
    """
    CLASSROOM_TYPES = (
        ('REGULAR', '普通教室'),
        ('LAB', '实验室'),
        ('MULTIMEDIA', '多媒体教室'),
        ('COMPUTER', '计算机教室'),
        ('MEETING', '会议室'),
        ('LECTURE', '阶梯教室'),
        ('OTHER', '其他'),
    )
    
    EQUIPMENT_TYPES = (
        ('NONE', '无设备'),
        ('BASIC', '基础设备（黑板、桌椅）'),
        ('MULTIMEDIA', '多媒体设备（投影、音响）'),
        ('COMPUTER', '计算机设备'),
        ('LAB', '实验设备'),
        ('FULL', '全套设备'),
    )
    
    code = models.CharField(max_length=20, unique=True, verbose_name='教室代码')
    name = models.CharField(max_length=100, verbose_name='教室名称')
    building = models.ForeignKey(Building, on_delete=models.CASCADE,
                                    related_name='classrooms', verbose_name='所属教学楼')
    floor = models.IntegerField(default=1, verbose_name='所在楼层')
    type = models.CharField(max_length=20, choices=CLASSROOM_TYPES, default='REGULAR', verbose_name='教室类型')
    equipment_level = models.CharField(max_length=20, choices=EQUIPMENT_TYPES, default='BASIC', verbose_name='设备等级')
    capacity = models.IntegerField(default=0, verbose_name='容纳人数')
    area = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name='教室面积(㎡)')
    department = models.ForeignKey('Department', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='classrooms', verbose_name='管理部门')
    manager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='managed_classrooms', verbose_name='教室管理员')
    description = models.TextField(blank=True, verbose_name='教室描述')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '教室'
        verbose_name_plural = '教室管理'
        ordering = ['building__code', 'floor', 'code']
    
    def __str__(self):
        return f"{self.code} - {self.name}"
    
    def get_allocated_equipment_count(self):
        from inventory.models import InventoryRecord
        return InventoryRecord.objects.filter(location__classroom=self).count()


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
