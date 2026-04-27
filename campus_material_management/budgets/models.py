from django.db import models
from django.conf import settings
from departments.models import Department
from materials.models import MaterialCategory


class DepartmentBudget(models.Model):
    """
    部门年度预算模型
    """
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SUBMITTED', '已提交'),
        ('APPROVED', '已批准'),
        ('REJECTED', '已拒绝'),
        ('EXPIRED', '已过期'),
    )
    
    department = models.ForeignKey(Department, on_delete=models.CASCADE,
                                    related_name='budgets', verbose_name='所属部门')
    category = models.ForeignKey(MaterialCategory, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='budgets', verbose_name='物资分类（为空表示全部门）')
    year = models.IntegerField(verbose_name='预算年度')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='预算总金额')
    used_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='已使用金额')
    reserved_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0,
                                            verbose_name='已预留金额（审批中）')
    warning_threshold = models.DecimalField(max_digits=5, decimal_places=2, default=80.0,
                                                help_text='预算预警阈值（百分比）', verbose_name='预警阈值')
    description = models.TextField(blank=True, verbose_name='预算说明')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                    related_name='created_budgets', verbose_name='创建人')
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='approved_budgets', verbose_name='批准人')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='批准时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '部门年度预算'
        verbose_name_plural = '部门年度预算管理'
        unique_together = ['department', 'category', 'year']
        ordering = ['-year', 'department__code']
    
    def __str__(self):
        category_name = self.category.name if self.category else '全部门'
        return f"{self.department.name} - {self.year}年 - {category_name}"
    
    def get_available_amount(self):
        """
        获取可用预算金额
        """
        return self.total_amount - self.used_amount - self.reserved_amount
    
    def get_usage_percentage(self):
        """
        获取预算使用百分比
        """
        if self.total_amount == 0:
            return 0
        return (self.used_amount / self.total_amount) * 100
    
    def is_over_budget(self):
        """
        检查是否超预算
        """
        return self.get_available_amount() < 0
    
    def is_warning(self):
        """
        检查是否达到预警阈值
        """
        return self.get_usage_percentage() >= self.warning_threshold


class BudgetTransaction(models.Model):
    """
    预算变动记录模型
    """
    TRANSACTION_TYPES = (
        ('ALLOCATE', '预算分配'),
        ('ADJUST', '预算调整'),
        ('RESERVE', '预算预留（申领）'),
        ('RELEASE', '预算释放（取消申领）'),
        ('USE', '预算使用（领用）'),
        ('RETURN', '预算退回（归还）'),
    )
    
    budget = models.ForeignKey(DepartmentBudget, on_delete=models.CASCADE,
                                related_name='transactions', verbose_name='关联预算')
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES, verbose_name='变动类型')
    amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='变动金额')
    before_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='变动前可用金额')
    after_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='变动后可用金额')
    reference_type = models.CharField(max_length=50, blank=True, verbose_name='关联单据类型')
    reference_id = models.IntegerField(null=True, blank=True, verbose_name='关联单据ID')
    reference_no = models.CharField(max_length=50, blank=True, verbose_name='关联单据编号')
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='budget_transactions', verbose_name='操作人')
    remark = models.TextField(blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='操作时间')
    
    class Meta:
        verbose_name = '预算变动记录'
        verbose_name_plural = '预算变动记录管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_transaction_type_display()} - {self.budget} - {self.amount}"


class BudgetWarning(models.Model):
    """
    预算预警记录模型
    """
    WARNING_LEVELS = (
        ('INFO', '信息'),
        ('WARNING', '警告'),
        ('DANGER', '危险'),
    )
    
    budget = models.ForeignKey(DepartmentBudget, on_delete=models.CASCADE,
                                related_name='warnings', verbose_name='关联预算')
    level = models.CharField(max_length=20, choices=WARNING_LEVELS, default='WARNING', verbose_name='预警级别')
    message = models.TextField(verbose_name='预警信息')
    usage_percentage = models.DecimalField(max_digits=5, decimal_places=2, verbose_name='当前使用百分比')
    is_resolved = models.BooleanField(default=False, verbose_name='是否已处理')
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='resolved_warnings', verbose_name='处理人')
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name='处理时间')
    resolved_remark = models.TextField(blank=True, verbose_name='处理备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '预算预警记录'
        verbose_name_plural = '预算预警记录管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_level_display()} - {self.budget} - {self.created_at}"
