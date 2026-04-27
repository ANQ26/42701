from django.db import models
from django.conf import settings
from departments.models import Department
from materials.models import Material, MaterialCategory
from inventory.models import StorageLocation


class MaintenancePlan(models.Model):
    """
    维保计划模型
    """
    MAINTENANCE_TYPES = (
        ('PREVENTIVE', '预防性维护'),
        ('CORRECTIVE', '纠正性维护'),
        ('CONDITION_BASED', '基于状态的维护'),
        ('PREDICTIVE', '预测性维护'),
    )
    
    CYCLE_UNITS = (
        ('DAYS', '天'),
        ('WEEKS', '周'),
        ('MONTHS', '月'),
        ('YEARS', '年'),
        ('USAGE_COUNT', '使用次数'),
        ('USAGE_HOURS', '使用小时'),
    )
    
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('ACTIVE', '生效中'),
        ('INACTIVE', '已停用'),
        ('EXPIRED', '已过期'),
    )
    
    plan_no = models.CharField(max_length=50, unique=True, verbose_name='计划编号')
    name = models.CharField(max_length=200, verbose_name='维保计划名称')
    type = models.CharField(max_length=20, choices=MAINTENANCE_TYPES, default='PREVENTIVE', verbose_name='维保类型')
    description = models.TextField(blank=True, verbose_name='计划描述')
    
    category = models.ForeignKey(MaterialCategory, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='maintenance_plans', verbose_name='适用物资分类')
    material = models.ForeignKey(Material, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='maintenance_plans', verbose_name='适用物资')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='maintenance_plans', verbose_name='适用部门')
    location = models.ForeignKey(StorageLocation, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='maintenance_plans', verbose_name='适用位置')
    
    cycle_value = models.IntegerField(verbose_name='维保周期值')
    cycle_unit = models.CharField(max_length=20, choices=CYCLE_UNITS, default='MONTHS', verbose_name='维保周期单位')
    warning_days = models.IntegerField(default=7, help_text='提前提醒天数', verbose_name='提前提醒天数')
    
    required_skills = models.TextField(blank=True, verbose_name='所需技能')
    estimated_duration = models.IntegerField(default=0, help_text='预计耗时（分钟）', verbose_name='预计耗时')
    estimated_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='预计费用')
    
    start_date = models.DateField(verbose_name='计划开始日期')
    end_date = models.DateField(null=True, blank=True, verbose_name='计划结束日期')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                    related_name='created_maintenance_plans', verbose_name='创建人')
    responsible_person = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                            related_name='responsible_maintenance_plans', verbose_name='负责人')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '维保计划'
        verbose_name_plural = '维保计划管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.plan_no} - {self.name}"
    
    def save(self, *args, **kwargs):
        if not self.plan_no:
            from datetime import datetime
            today = datetime.now()
            count = MaintenancePlan.objects.filter(created_at__year=today.year, 
                                                    created_at__month=today.month).count() + 1
            self.plan_no = f"MP{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class MaintenanceTask(models.Model):
    """
    维保任务模型
    """
    STATUS_CHOICES = (
        ('PENDING', '待执行'),
        ('ASSIGNED', '已分配'),
        ('IN_PROGRESS', '执行中'),
        ('COMPLETED', '已完成'),
        ('OVERDUE', '已逾期'),
        ('CANCELLED', '已取消'),
    )
    
    PRIORITY_CHOICES = (
        ('LOW', '低'),
        ('MEDIUM', '中'),
        ('HIGH', '高'),
        ('URGENT', '紧急'),
    )
    
    task_no = models.CharField(max_length=50, unique=True, verbose_name='任务编号')
    plan = models.ForeignKey(MaintenancePlan, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='tasks', verbose_name='关联维保计划')
    title = models.CharField(max_length=200, verbose_name='任务标题')
    description = models.TextField(blank=True, verbose_name='任务描述')
    
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='maintenance_tasks', verbose_name='维保物资')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='maintenance_tasks', verbose_name='存放位置')
    
    planned_date = models.DateField(verbose_name='计划执行日期')
    deadline_date = models.DateField(verbose_name='截止日期')
    actual_date = models.DateField(null=True, blank=True, verbose_name='实际执行日期')
    
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='MEDIUM', verbose_name='优先级')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING', verbose_name='状态')
    
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='assigned_maintenance_tasks', verbose_name='分配给')
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='completed_maintenance_tasks', verbose_name='完成人')
    
    estimated_duration = models.IntegerField(default=0, help_text='预计耗时（分钟）', verbose_name='预计耗时')
    actual_duration = models.IntegerField(default=0, help_text='实际耗时（分钟）', verbose_name='实际耗时')
    actual_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='实际费用')
    
    result = models.TextField(blank=True, verbose_name='执行结果')
    issues_found = models.TextField(blank=True, verbose_name='发现问题')
    next_maintenance_date = models.DateField(null=True, blank=True, verbose_name='下次维保日期')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '维保任务'
        verbose_name_plural = '维保任务管理'
        ordering = ['-planned_date', '-priority']
    
    def __str__(self):
        return f"{self.task_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.task_no:
            from datetime import datetime
            today = datetime.now()
            count = MaintenanceTask.objects.filter(created_at__year=today.year, 
                                                    created_at__month=today.month).count() + 1
            self.task_no = f"MT{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class ReplacementPlan(models.Model):
    """
    定期更换计划模型
    """
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('ACTIVE', '生效中'),
        ('INACTIVE', '已停用'),
        ('EXPIRED', '已过期'),
    )
    
    CYCLE_UNITS = (
        ('DAYS', '天'),
        ('WEEKS', '周'),
        ('MONTHS', '月'),
        ('YEARS', '年'),
        ('USAGE_COUNT', '使用次数'),
        ('USAGE_HOURS', '使用小时'),
    )
    
    plan_no = models.CharField(max_length=50, unique=True, verbose_name='计划编号')
    name = models.CharField(max_length=200, verbose_name='更换计划名称')
    description = models.TextField(blank=True, verbose_name='计划描述')
    
    category = models.ForeignKey(MaterialCategory, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='replacement_plans', verbose_name='适用物资分类')
    material = models.ForeignKey(Material, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='replacement_plans', verbose_name='适用物资')
    
    cycle_value = models.IntegerField(verbose_name='更换周期值')
    cycle_unit = models.CharField(max_length=20, choices=CYCLE_UNITS, default='MONTHS', verbose_name='更换周期单位')
    warning_days = models.IntegerField(default=15, help_text='提前提醒天数', verbose_name='提前提醒天数')
    
    replacement_material = models.ForeignKey(Material, on_delete=models.SET_NULL, null=True, blank=True,
                                                related_name='replacement_for', verbose_name='更换用物资')
    estimated_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='预计更换费用')
    
    start_date = models.DateField(verbose_name='计划开始日期')
    end_date = models.DateField(null=True, blank=True, verbose_name='计划结束日期')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                    related_name='created_replacement_plans', verbose_name='创建人')
    responsible_person = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                            related_name='responsible_replacement_plans', verbose_name='负责人')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '定期更换计划'
        verbose_name_plural = '定期更换计划管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.plan_no} - {self.name}"
    
    def save(self, *args, **kwargs):
        if not self.plan_no:
            from datetime import datetime
            today = datetime.now()
            count = ReplacementPlan.objects.filter(created_at__year=today.year, 
                                                    created_at__month=today.month).count() + 1
            self.plan_no = f"RP{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class ReplacementTask(models.Model):
    """
    更换任务模型
    """
    STATUS_CHOICES = (
        ('PENDING', '待执行'),
        ('ASSIGNED', '已分配'),
        ('IN_PROGRESS', '执行中'),
        ('COMPLETED', '已完成'),
        ('OVERDUE', '已逾期'),
        ('CANCELLED', '已取消'),
    )
    
    PRIORITY_CHOICES = (
        ('LOW', '低'),
        ('MEDIUM', '中'),
        ('HIGH', '高'),
        ('URGENT', '紧急'),
    )
    
    task_no = models.CharField(max_length=50, unique=True, verbose_name='任务编号')
    plan = models.ForeignKey(ReplacementPlan, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='tasks', verbose_name='关联更换计划')
    title = models.CharField(max_length=200, verbose_name='任务标题')
    description = models.TextField(blank=True, verbose_name='任务描述')
    
    old_material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                        related_name='replacement_old_tasks', verbose_name='待更换物资')
    old_location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                        related_name='replacement_old_tasks', verbose_name='旧物资位置')
    old_quantity = models.IntegerField(verbose_name='更换数量')
    
    new_material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                        related_name='replacement_new_tasks', verbose_name='新物资')
    new_location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                        related_name='replacement_new_tasks', verbose_name='新物资位置')
    new_quantity = models.IntegerField(verbose_name='新物资数量')
    
    planned_date = models.DateField(verbose_name='计划更换日期')
    deadline_date = models.DateField(verbose_name='截止日期')
    actual_date = models.DateField(null=True, blank=True, verbose_name='实际更换日期')
    
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='MEDIUM', verbose_name='优先级')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING', verbose_name='状态')
    
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='assigned_replacement_tasks', verbose_name='分配给')
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='completed_replacement_tasks', verbose_name='完成人')
    
    estimated_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='预计费用')
    actual_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='实际费用')
    
    old_material_disposal = models.TextField(blank=True, verbose_name='旧物资处理方式')
    result = models.TextField(blank=True, verbose_name='更换结果')
    next_replacement_date = models.DateField(null=True, blank=True, verbose_name='下次更换日期')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '更换任务'
        verbose_name_plural = '更换任务管理'
        ordering = ['-planned_date', '-priority']
    
    def __str__(self):
        return f"{self.task_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.task_no:
            from datetime import datetime
            today = datetime.now()
            count = ReplacementTask.objects.filter(created_at__year=today.year, 
                                                    created_at__month=today.month).count() + 1
            self.task_no = f"RT{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class MaterialUsageRecord(models.Model):
    """
    物资使用记录模型
    """
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='usage_records', verbose_name='物资')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='usage_records', verbose_name='存放位置')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                related_name='material_usage_records', verbose_name='使用人')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='usage_records', verbose_name='使用部门')
    
    usage_type = models.CharField(max_length=20, choices=[
        ('NORMAL', '正常使用'),
        ('MAINTENANCE', '维保使用'),
        ('TRAINING', '培训使用'),
        ('TEST', '测试使用'),
        ('OTHER', '其他用途'),
    ], default='NORMAL', verbose_name='使用类型')
    
    usage_count = models.IntegerField(default=0, verbose_name='使用次数')
    usage_hours = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='使用小时数')
    
    start_time = models.DateTimeField(verbose_name='开始使用时间')
    end_time = models.DateTimeField(null=True, blank=True, verbose_name='结束使用时间')
    
    condition_before = models.CharField(max_length=20, choices=[
        ('NEW', '完好如新'),
        ('GOOD', '状态良好'),
        ('FAIR', '一般状态'),
        ('DAMAGED', '有损坏'),
    ], default='GOOD', verbose_name='使用前状态')
    
    condition_after = models.CharField(max_length=20, choices=[
        ('NEW', '完好如新'),
        ('GOOD', '状态良好'),
        ('FAIR', '一般状态'),
        ('DAMAGED', '有损坏'),
        ('BROKEN', '已损坏'),
    ], default='GOOD', verbose_name='使用后状态')
    
    issues_found = models.TextField(blank=True, verbose_name='发现问题')
    remark = models.TextField(blank=True, verbose_name='备注')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '物资使用记录'
        verbose_name_plural = '物资使用记录管理'
        ordering = ['-start_time']
    
    def __str__(self):
        return f"{self.material.name} - {self.user.get_full_name()} - {self.start_time}"
