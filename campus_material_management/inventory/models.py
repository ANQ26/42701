from django.db import models
from django.conf import settings
from departments.models import Department
from materials.models import Material


class StorageLocation(models.Model):
    """
    库存位置模型，管理物资存放的仓库、货架、教室等位置
    """
    LOCATION_TYPES = (
        ('WAREHOUSE', '仓库'),
        ('SHELF', '货架'),
        ('CABINET', '文件柜'),
        ('ROOM', '房间'),
        ('CLASSROOM', '教室'),
        ('LABORATORY', '实验室'),
        ('OFFICE', '办公室'),
        ('OTHER', '其他位置'),
    )
    
    code = models.CharField(max_length=20, unique=True, verbose_name='位置代码')
    name = models.CharField(max_length=100, verbose_name='位置名称')
    type = models.CharField(max_length=20, choices=LOCATION_TYPES, default='WAREHOUSE', verbose_name='位置类型')
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='children', verbose_name='上级位置')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='storage_locations', verbose_name='所属部门')
    classroom = models.ForeignKey('departments.Classroom', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='storage_locations', verbose_name='关联教室')
    manager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='managed_locations', verbose_name='位置管理员')
    description = models.TextField(blank=True, verbose_name='位置描述')
    capacity = models.IntegerField(default=0, help_text='0 表示无限制', verbose_name='容量限制')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '库存位置'
        verbose_name_plural = '库存位置管理'
        ordering = ['code']
    
    def __str__(self):
        return f"{self.code} - {self.name}"
    
    def get_full_path(self):
        path = [self.name]
        current = self.parent
        while current:
            path.insert(0, current.name)
            current = current.parent
        return ' > '.join(path)


class InventoryRecord(models.Model):
    """
    库存记录模型，管理物资在各个位置的库存数量
    """
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='inventory_locations', verbose_name='物资')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='inventory_items', verbose_name='存放位置')
    quantity = models.IntegerField(default=0, verbose_name='库存数量')
    min_stock = models.IntegerField(default=0, verbose_name='最低库存预警值')
    max_stock = models.IntegerField(default=0, help_text='0 表示无限制', verbose_name='最高库存限制')
    last_counted_at = models.DateTimeField(null=True, blank=True, verbose_name='最后盘点时间')
    last_counted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='counted_inventories', verbose_name='最后盘点人')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '库存记录'
        verbose_name_plural = '库存记录管理'
        unique_together = ['material', 'location']
        ordering = ['material__code', 'location__code']
    
    def __str__(self):
        return f"{self.material.name} - {self.location.name} ({self.quantity})"
    
    def is_low_stock(self):
        """
        检查是否低于最低库存
        """
        return self.quantity <= self.min_stock
    
    def is_high_stock(self):
        """
        检查是否超过最高库存
        """
        if self.max_stock == 0:
            return False
        return self.quantity >= self.max_stock


class InventoryTransaction(models.Model):
    """
    库存变动记录模型，记录所有库存变更操作
    """
    TRANSACTION_TYPES = (
        ('PURCHASE_IN', '采购入库'),
        ('RETURN_IN', '归还入库'),
        ('TRANSFER_IN', '调拨入库'),
        ('ADJUST_IN', '盘盈调整'),
        ('ISSUE_OUT', '领用出库'),
        ('TRANSFER_OUT', '调拨出库'),
        ('ADJUST_OUT', '盘亏调整'),
        ('WRITEOFF', '损耗核销'),
    )
    
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES, verbose_name='变动类型')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='transactions', verbose_name='物资')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='transactions', verbose_name='存放位置')
    quantity = models.IntegerField(verbose_name='变动数量')
    before_quantity = models.IntegerField(verbose_name='变动前数量')
    after_quantity = models.IntegerField(verbose_name='变动后数量')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='总金额')
    reference_type = models.CharField(max_length=50, blank=True, verbose_name='关联单据类型')
    reference_id = models.IntegerField(null=True, blank=True, verbose_name='关联单据ID')
    reference_no = models.CharField(max_length=50, blank=True, verbose_name='关联单据编号')
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='inventory_transactions', verbose_name='操作人')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='inventory_transactions', verbose_name='所属部门')
    remark = models.TextField(blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='操作时间')
    
    class Meta:
        verbose_name = '库存变动记录'
        verbose_name_plural = '库存变动记录管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_transaction_type_display()} - {self.material.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        if not self.total_amount:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)
