from django.contrib.auth.models import AbstractUser
from django.db import models
from departments.models import Department


class CustomUser(AbstractUser):
    """
    自定义用户模型，扩展 Django 默认的 User 模型
    """
    GENDER_CHOICES = (
        ('M', '男'),
        ('F', '女'),
        ('U', '未知'),
    )
    
    USER_ROLES = (
        ('ADMIN', '系统管理员'),
        ('DEPT_ADMIN', '部门管理员'),
        ('STAFF', '普通教职工'),
        ('APPROVER', '审批人员'),
        ('AUDITOR', '审计人员'),
    )
    
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES, default='U', verbose_name='性别')
    phone = models.CharField(max_length=20, blank=True, verbose_name='联系电话')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, 
                                    related_name='members', verbose_name='所属部门')
    role = models.CharField(max_length=20, choices=USER_ROLES, default='STAFF', verbose_name='用户角色')
    employee_id = models.CharField(max_length=20, unique=True, blank=True, null=True, verbose_name='工号')
    position = models.CharField(max_length=100, blank=True, verbose_name='职位')
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True, verbose_name='头像')
    
    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户管理'
        ordering = ['-date_joined']
    
    def __str__(self):
        return f"{self.username} - {self.get_full_name()}"
    
    def get_full_name(self):
        return f"{self.last_name}{self.first_name}" if self.first_name or self.last_name else self.username
    
    def is_admin(self):
        return self.role == 'ADMIN'
    
    def is_dept_admin(self):
        return self.role in ['ADMIN', 'DEPT_ADMIN']
    
    def is_approver(self):
        return self.role in ['ADMIN', 'DEPT_ADMIN', 'APPROVER']
    
    def get_department_name(self):
        return self.department.name if self.department else '未分配部门'
