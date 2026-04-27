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
    supplier = models.CharField(max_length=200, blank=True, verbose_name='供应商')
    warranty_period = models.IntegerField(default=0, help_text='保修期限（月）', verbose_name='保修期限')
    lifespan = models.IntegerField(default=0, help_text='预计使用寿命（月）', verbose_name='使用寿命')
    is_consumable = models.BooleanField(default=True, verbose_name='是否为耗材')
    is_asset = models.BooleanField(default=False, verbose_name='是否为固定资产')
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
