from django.db import models
from django.conf import settings
from departments.models import Department


class MaterialCategory(models.Model):
    """
    物资分类模型
    """
    CATEGORY_TYPES = (
        ('OFFICE', '办公用品'),
        ('TEACHING', '教学耗材'),
        ('LAB', '实验耗材'),
        ('IT', 'IT设备'),
        ('MAINTENANCE', '维修耗材'),
        ('OTHER', '其他物资'),
    )
    
    code = models.CharField(max_length=20, unique=True, verbose_name='分类代码')
    name = models.CharField(max_length=100, verbose_name='分类名称')
    type = models.CharField(max_length=20, choices=CATEGORY_TYPES, default='OFFICE', verbose_name='分类类型')
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='children', verbose_name='上级分类')
    description = models.TextField(blank=True, verbose_name='分类描述')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '物资分类'
        verbose_name_plural = '物资分类管理'
        ordering = ['code']
    
    def __str__(self):
        return f"{self.code} - {self.name}"


class Material(models.Model):
    """
    物资模型，管理物资的基本信息
    """
    STATUS_CHOICES = (
        ('ACTIVE', '正常使用'),
        ('INACTIVE', '停用'),
        ('DISCONTINUED', '停产'),
    )
    
    code = models.CharField(max_length=50, unique=True, verbose_name='物资编码')
    name = models.CharField(max_length=200, verbose_name='物资名称')
    category = models.ForeignKey(MaterialCategory, on_delete=models.PROTECT,
                                    related_name='materials', verbose_name='物资分类')
    specification = models.CharField(max_length=200, blank=True, verbose_name='规格型号')
    unit = models.CharField(max_length=20, verbose_name='计量单位')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    description = models.TextField(blank=True, verbose_name='物资描述')
    image = models.ImageField(upload_to='materials/', blank=True, null=True, verbose_name='物资图片')
    brand = models.CharField(max_length=100, blank=True, verbose_name='品牌')
    model = models.CharField(max_length=100, blank=True, verbose_name='型号')
    supplier = models.CharField(max_length=200, blank=True, verbose_name='供应商')
    supplier_contact = models.CharField(max_length=100, blank=True, verbose_name='供应商联系人')
    supplier_phone = models.CharField(max_length=50, blank=True, verbose_name='供应商电话')
    warranty_period = models.IntegerField(default=0, help_text='保修期限（月）', verbose_name='保修期限')
    lifespan = models.IntegerField(default=0, help_text='预计使用寿命（月）', verbose_name='使用寿命')
    is_consumable = models.BooleanField(default=True, verbose_name='是否为耗材')
    is_asset = models.BooleanField(default=False, verbose_name='是否为固定资产')
    requires_serial = models.BooleanField(default=False, verbose_name='是否需要序列号管理')
    min_stock = models.IntegerField(default=0, verbose_name='最低库存预警值')
    max_stock = models.IntegerField(default=0, help_text='0 表示无限制', verbose_name='最高库存限制')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE', verbose_name='状态')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '物资'
        verbose_name_plural = '物资管理'
        ordering = ['code']
    
    def __str__(self):
        return f"{self.code} - {self.name}"
    
    def get_total_stock(self):
        """
        获取总库存数量
        """
        return sum(location.quantity for location in self.inventory_locations.all())
    
    def is_low_stock(self):
        """
        检查是否低于最低库存
        """
        return self.get_total_stock() <= self.min_stock
    
    def is_high_stock(self):
        """
        检查是否超过最高库存
        """
        if self.max_stock == 0:
            return False
        return self.get_total_stock() >= self.max_stock
    
    def get_equipment_count(self):
        """
        获取设备实例数量
        """
        return self.equipments.count()
    
    def get_available_equipment_count(self):
        """
        获取可用设备数量
        """
        return self.equipments.filter(status__in=['AVAILABLE', 'IN_USE']).count()


class Equipment(models.Model):
    """
    设备实例模型 - 用于追踪单台固定资产设备
    """
    EQUIPMENT_STATUS = (
        ('AVAILABLE', '可用'),
        ('IN_USE', '使用中'),
        ('IN_REPAIR', '维修中'),
        ('LOANED', '已借出'),
        ('ALLOCATED', '已分配'),
        ('DEPRECATED', '待报废'),
        ('DISPOSED', '已处置'),
        ('LOST', '丢失'),
    )
    
    CONDITION_STATUS = (
        ('NEW', '全新'),
        ('EXCELLENT', '优秀'),
        ('GOOD', '良好'),
        ('FAIR', '一般'),
        ('POOR', '较差'),
        ('BROKEN', '损坏'),
    )
    
    asset_no = models.CharField(max_length=50, unique=True, verbose_name='资产编号')
    serial_number = models.CharField(max_length=100, blank=True, verbose_name='序列号')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='equipments', verbose_name='设备类型')
    name = models.CharField(max_length=200, verbose_name='设备名称')
    specification = models.CharField(max_length=200, blank=True, verbose_name='规格型号')
    
    purchase_date = models.DateField(null=True, blank=True, verbose_name='购入日期')
    purchase_order = models.ForeignKey('workflows.PurchaseOrder', on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='equipments', verbose_name='采购订单')
    original_value = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='原值')
    residual_value = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='残值')
    accumulated_depreciation = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='累计折旧')
    net_value = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='净值')
    
    location = models.ForeignKey('inventory.StorageLocation', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='equipments', verbose_name='存放位置')
    classroom = models.ForeignKey('departments.Classroom', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='equipments', verbose_name='所在教室')
    department = models.ForeignKey('departments.Department', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='equipments', verbose_name='所属部门')
    manager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='managed_equipments', verbose_name='设备管理员')
    
    status = models.CharField(max_length=20, choices=EQUIPMENT_STATUS, default='AVAILABLE', verbose_name='设备状态')
    condition = models.CharField(max_length=20, choices=CONDITION_STATUS, default='GOOD', verbose_name='设备成色')
    
    warranty_expiry_date = models.DateField(null=True, blank=True, verbose_name='保修到期日期')
    lifespan_months = models.IntegerField(default=0, help_text='预计使用年限（月）', verbose_name='使用年限')
    
    usage_count = models.IntegerField(default=0, verbose_name='使用次数')
    usage_hours = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='累计使用小时数')
    repair_count = models.IntegerField(default=0, verbose_name='维修次数')
    last_repair_date = models.DateField(null=True, blank=True, verbose_name='最后维修日期')
    last_maintenance_date = models.DateField(null=True, blank=True, verbose_name='最后保养日期')
    next_maintenance_date = models.DateField(null=True, blank=True, verbose_name='下次保养日期')
    
    allocation = models.ForeignKey('workflows.EquipmentAllocation', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='equipments', verbose_name='分配记录')
    
    remark = models.TextField(blank=True, verbose_name='备注')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '设备'
        verbose_name_plural = '设备管理'
        ordering = ['asset_no']
    
    def __str__(self):
        return f"{self.asset_no} - {self.name}"
    
    def save(self, *args, **kwargs):
        if not self.asset_no:
            from datetime import datetime
            today = datetime.now()
            count = Equipment.objects.filter(created_at__year=today.year, 
                                              created_at__month=today.month).count() + 1
            self.asset_no = f"EQ{today.strftime('%Y%m')}{count:06d}"
        
        if self.original_value > 0 and self.accumulated_depreciation >= 0:
            self.net_value = self.original_value - self.accumulated_depreciation
        
        super().save(*args, **kwargs)
    
    def get_depreciation_percentage(self):
        """
        获取折旧百分比
        """
        if self.original_value == 0:
            return 0
        return (self.accumulated_depreciation / self.original_value) * 100
    
    def is_warranty_valid(self):
        """
        检查保修是否有效
        """
        if not self.warranty_expiry_date:
            return False
        from django.utils import timezone
        return self.warranty_expiry_date >= timezone.now().date()
    
    def get_usage_status(self):
        """
        获取使用状态说明
        """
        status_map = {
            'AVAILABLE': '设备可用，可进行分配或领用',
            'IN_USE': '设备正在使用中',
            'IN_REPAIR': '设备正在维修',
            'LOANED': '设备已借出',
            'ALLOCATED': '设备已分配到指定位置',
            'DEPRECATED': '设备待报废处理',
            'DISPOSED': '设备已处置',
            'LOST': '设备已丢失',
        }
        return status_map.get(self.status, '未知状态')


class EquipmentStatusHistory(models.Model):
    """
    设备状态变更历史记录
    """
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE,
                                    related_name='status_history', verbose_name='设备')
    from_status = models.CharField(max_length=20, choices=Equipment.EQUIPMENT_STATUS, verbose_name='变更前状态')
    to_status = models.CharField(max_length=20, choices=Equipment.EQUIPMENT_STATUS, verbose_name='变更后状态')
    from_condition = models.CharField(max_length=20, choices=Equipment.CONDITION_STATUS, null=True, blank=True,
                                        verbose_name='变更前成色')
    to_condition = models.CharField(max_length=20, choices=Equipment.CONDITION_STATUS, null=True, blank=True,
                                      verbose_name='变更后成色')
    
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='equipment_status_changes', verbose_name='操作人')
    reason = models.TextField(verbose_name='变更原因')
    remark = models.TextField(blank=True, verbose_name='备注')
    
    reference_type = models.CharField(max_length=50, blank=True, verbose_name='关联单据类型')
    reference_id = models.IntegerField(null=True, blank=True, verbose_name='关联单据ID')
    reference_no = models.CharField(max_length=50, blank=True, verbose_name='关联单据编号')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='变更时间')
    
    class Meta:
        verbose_name = '设备状态历史'
        verbose_name_plural = '设备状态历史管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.equipment.asset_no} - {self.from_status} → {self.to_status}"
