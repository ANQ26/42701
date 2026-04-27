from django.db import models
from django.conf import settings
from departments.models import Department
from materials.models import Material
from inventory.models import StorageLocation


class InventoryCheckPlan(models.Model):
    """
    库存盘点计划模型
    """
    CHECK_TYPES = (
        ('FULL', '全盘'),
        ('PARTIAL', '抽盘'),
        ('CATEGORY', '按分类'),
        ('LOCATION', '按位置'),
        ('CYCLE', '循环盘点'),
    )
    
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SCHEDULED', '已计划'),
        ('IN_PROGRESS', '进行中'),
        ('COMPLETED', '已完成'),
        ('CANCELLED', '已取消'),
    )
    
    plan_no = models.CharField(max_length=50, unique=True, verbose_name='计划编号')
    name = models.CharField(max_length=200, verbose_name='盘点计划名称')
    check_type = models.CharField(max_length=20, choices=CHECK_TYPES, default='FULL', verbose_name='盘点类型')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='check_plans', verbose_name='所属部门')
    location = models.ForeignKey(StorageLocation, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='check_plans', verbose_name='盘点位置')
    category = models.ForeignKey('materials.MaterialCategory', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='check_plans', verbose_name='物资分类')
    description = models.TextField(blank=True, verbose_name='计划说明')
    planned_date = models.DateField(verbose_name='计划盘点日期')
    deadline_date = models.DateField(null=True, blank=True, verbose_name='完成截止日期')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                    related_name='created_check_plans', verbose_name='创建人')
    responsible_person = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                            related_name='responsible_check_plans', verbose_name='负责人')
    started_at = models.DateTimeField(null=True, blank=True, verbose_name='开始时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '盘点计划'
        verbose_name_plural = '盘点计划管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.plan_no} - {self.name}"
    
    def save(self, *args, **kwargs):
        if not self.plan_no:
            from datetime import datetime
            today = datetime.now()
            count = InventoryCheckPlan.objects.filter(created_at__year=today.year, 
                                                        created_at__month=today.month).count() + 1
            self.plan_no = f"ICP{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class InventoryCheckRecord(models.Model):
    """
    库存盘点记录模型
    """
    STATUS_CHOICES = (
        ('PENDING', '待盘点'),
        ('IN_PROGRESS', '盘点中'),
        ('COMPLETED', '已完成'),
        ('CONFIRMED', '已确认'),
    )
    
    plan = models.ForeignKey(InventoryCheckPlan, on_delete=models.CASCADE,
                                related_name='check_records', verbose_name='所属盘点计划')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='check_records', verbose_name='物资')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='check_records', verbose_name='存放位置')
    expected_quantity = models.IntegerField(verbose_name='系统库存数量')
    actual_quantity = models.IntegerField(null=True, blank=True, verbose_name='实际盘点数量')
    difference = models.IntegerField(null=True, blank=True, verbose_name='差异数量')
    difference_amount = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True,
                                                verbose_name='差异金额')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING', verbose_name='状态')
    checker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='checked_records', verbose_name='盘点人')
    checked_at = models.DateTimeField(null=True, blank=True, verbose_name='盘点时间')
    remark = models.CharField(max_length=200, blank=True, verbose_name='盘点备注')
    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='confirmed_check_records', verbose_name='确认人')
    confirmed_at = models.DateTimeField(null=True, blank=True, verbose_name='确认时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '盘点记录'
        verbose_name_plural = '盘点记录管理'
        unique_together = ['plan', 'material', 'location']
        ordering = ['plan', 'material__code', 'location__code']
    
    def __str__(self):
        return f"{self.plan.plan_no} - {self.material.name} - {self.expected_quantity}"
    
    def save(self, *args, **kwargs):
        if self.actual_quantity is not None:
            self.difference = self.actual_quantity - self.expected_quantity
            self.difference_amount = self.difference * self.unit_price
        super().save(*args, **kwargs)


class InventoryAdjustment(models.Model):
    """
    库存调整（盘盈盘亏）模型
    """
    ADJUSTMENT_TYPES = (
        ('PROFIT', '盘盈'),
        ('LOSS', '盘亏'),
    )
    
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SUBMITTED', '已提交'),
        ('APPROVING', '审批中'),
        ('APPROVED', '已批准'),
        ('COMPLETED', '已完成'),
        ('CANCELLED', '已取消'),
    )
    
    adjustment_no = models.CharField(max_length=50, unique=True, verbose_name='调整单号')
    check_record = models.ForeignKey(InventoryCheckRecord, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='adjustments', verbose_name='关联盘点记录')
    check_plan = models.ForeignKey(InventoryCheckPlan, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='adjustments', verbose_name='关联盘点计划')
    adjustment_type = models.CharField(max_length=20, choices=ADJUSTMENT_TYPES, verbose_name='调整类型')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='inventory_adjustments', verbose_name='物资')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='inventory_adjustments', verbose_name='存放位置')
    quantity = models.IntegerField(verbose_name='调整数量')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='总金额')
    reason = models.TextField(verbose_name='调整原因')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                    related_name='created_adjustments', verbose_name='创建人')
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='approved_adjustments', verbose_name='批准人')
    executed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='executed_adjustments', verbose_name='执行人')
    executed_at = models.DateTimeField(null=True, blank=True, verbose_name='执行时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '库存调整'
        verbose_name_plural = '库存调整管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.adjustment_no} - {self.get_adjustment_type_display()} - {self.material.name}"
    
    def save(self, *args, **kwargs):
        if not self.adjustment_no:
            from datetime import datetime
            today = datetime.now()
            count = InventoryAdjustment.objects.filter(created_at__year=today.year, 
                                                        created_at__month=today.month).count() + 1
            self.adjustment_no = f"IA{today.strftime('%Y%m')}{count:04d}"
        if not self.total_amount:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class InventoryFlowTrace(models.Model):
    """
    库存流向追踪模型，记录物资的完整流转历史
    """
    FLOW_TYPES = (
        ('PURCHASE_IN', '采购入库'),
        ('RETURN_IN', '归还入库'),
        ('TRANSFER_IN', '调拨入库'),
        ('ADJUST_IN', '盘盈入库'),
        ('ISSUE_OUT', '领用出库'),
        ('TRANSFER_OUT', '调拨出库'),
        ('ADJUST_OUT', '盘亏出库'),
        ('WRITEOFF', '损耗核销'),
    )
    
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='flow_traces', verbose_name='物资')
    flow_type = models.CharField(max_length=20, choices=FLOW_TYPES, verbose_name='流转类型')
    quantity = models.IntegerField(verbose_name='流转数量')
    from_location = models.ForeignKey(StorageLocation, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='outgoing_flows', verbose_name='来源位置')
    to_location = models.ForeignKey(StorageLocation, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='incoming_flows', verbose_name='目标位置')
    from_department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                            related_name='outgoing_flows', verbose_name='来源部门')
    to_department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='incoming_flows', verbose_name='目标部门')
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                    related_name='flow_traces', verbose_name='操作人')
    reference_type = models.CharField(max_length=50, blank=True, verbose_name='关联单据类型')
    reference_id = models.IntegerField(null=True, blank=True, verbose_name='关联单据ID')
    reference_no = models.CharField(max_length=50, blank=True, verbose_name='关联单据编号')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='总金额')
    before_quantity = models.IntegerField(verbose_name='操作前库存')
    after_quantity = models.IntegerField(verbose_name='操作后库存')
    remark = models.TextField(blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='操作时间')
    
    class Meta:
        verbose_name = '库存流向追踪'
        verbose_name_plural = '库存流向追踪管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.material.name} - {self.get_flow_type_display()} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        if not self.total_amount:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)
