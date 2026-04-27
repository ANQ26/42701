from django.db import models
from django.conf import settings
from departments.models import Department
from materials.models import Material
from inventory.models import StorageLocation
from budgets.models import DepartmentBudget


class ApprovalFlow(models.Model):
    """
    审批流程定义模型
    """
    FLOW_TYPES = (
        ('REQUISITION', '物资申领'),
        ('PURCHASE', '采购申请'),
        ('ISSUE', '物资领用'),
        ('RETURN', '物资归还'),
        ('TRANSFER', '物资调拨'),
        ('WRITEOFF', '损耗核销'),
        ('BUDGET', '预算调整'),
        ('INVENTORY_CHECK', '盘点调整'),
        ('EQUIPMENT_ALLOCATION', '设备分配'),
        ('REPAIR', '维修报修'),
        ('DISPOSAL', '报废处置'),
    )
    
    name = models.CharField(max_length=100, verbose_name='流程名称')
    type = models.CharField(max_length=20, choices=FLOW_TYPES, verbose_name='流程类型')
    description = models.TextField(blank=True, verbose_name='流程描述')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '审批流程'
        verbose_name_plural = '审批流程管理'
        ordering = ['type', 'name']
    
    def __str__(self):
        return f"{self.get_type_display()} - {self.name}"


class ApprovalNode(models.Model):
    """
    审批节点模型
    """
    APPROVAL_TYPES = (
        ('AND', '全部通过'),
        ('OR', '任一通过'),
        ('SEQUENTIAL', '顺序审批'),
    )
    
    flow = models.ForeignKey(ApprovalFlow, on_delete=models.CASCADE,
                                related_name='nodes', verbose_name='所属流程')
    name = models.CharField(max_length=100, verbose_name='节点名称')
    order = models.IntegerField(verbose_name='审批顺序')
    approval_type = models.CharField(max_length=20, choices=APPROVAL_TYPES, default='SEQUENTIAL',
                                        verbose_name='审批方式')
    approver_roles = models.CharField(max_length=200, blank=True,
                                        help_text='审批角色，多个角色用逗号分隔', verbose_name='审批角色')
    approvers = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True,
                                        related_name='approval_nodes', verbose_name='指定审批人')
    auto_approve_amount = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True,
                                                help_text='低于此金额自动通过', verbose_name='自动审批金额')
    is_final = models.BooleanField(default=False, verbose_name='是否最终节点')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '审批节点'
        verbose_name_plural = '审批节点管理'
        unique_together = ['flow', 'order']
        ordering = ['flow', 'order']
    
    def __str__(self):
        return f"{self.flow.name} - {self.order}. {self.name}"


class ApprovalRecord(models.Model):
    """
    审批记录模型
    """
    APPROVAL_RESULTS = (
        ('PENDING', '待审批'),
        ('APPROVED', '已通过'),
        ('REJECTED', '已拒绝'),
        ('TRANSFERRED', '已转审'),
        ('WITHDRAWN', '已撤回'),
    )
    
    flow_instance_type = models.CharField(max_length=50, verbose_name='流程实例类型')
    flow_instance_id = models.IntegerField(verbose_name='流程实例ID')
    node = models.ForeignKey(ApprovalNode, on_delete=models.PROTECT,
                                related_name='records', verbose_name='审批节点')
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='approval_records', verbose_name='审批人')
    result = models.CharField(max_length=20, choices=APPROVAL_RESULTS, default='PENDING', verbose_name='审批结果')
    comment = models.TextField(blank=True, verbose_name='审批意见')
    transferred_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='transferred_approvals', verbose_name='转审人')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审批时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '审批记录'
        verbose_name_plural = '审批记录管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.flow_instance_type} - {self.node.name} - {self.get_result_display()}"


class Requisition(models.Model):
    """
    物资申领单模型
    """
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SUBMITTED', '已提交'),
        ('APPROVING', '审批中'),
        ('APPROVED', '已批准'),
        ('REJECTED', '已拒绝'),
        ('WITHDRAWN', '已撤回'),
        ('COMPLETED', '已完成'),
    )
    
    requisition_no = models.CharField(max_length=50, unique=True, verbose_name='申领单号')
    department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                    related_name='requisitions', verbose_name='申请部门')
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='requisitions', verbose_name='申请人')
    title = models.CharField(max_length=200, verbose_name='申领事由')
    purpose = models.TextField(blank=True, verbose_name='用途说明')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='总金额')
    budget = models.ForeignKey(DepartmentBudget, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='requisitions', verbose_name='关联预算')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    current_approval_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, blank=True,
                                                related_name='pending_requisitions', verbose_name='当前审批节点')
    is_budget_warning = models.BooleanField(default=False, verbose_name='是否触发预算预警')
    is_over_budget = models.BooleanField(default=False, verbose_name='是否超预算')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='提交时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    
    class Meta:
        verbose_name = '物资申领单'
        verbose_name_plural = '物资申领单管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.requisition_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.requisition_no:
            from datetime import datetime
            today = datetime.now()
            count = Requisition.objects.filter(created_at__year=today.year, 
                                                created_at__month=today.month).count() + 1
            self.requisition_no = f"REQ{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class RequisitionItem(models.Model):
    """
    物资申领明细模型
    """
    requisition = models.ForeignKey(Requisition, on_delete=models.CASCADE,
                                        related_name='items', verbose_name='所属申领单')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='requisition_items', verbose_name='物资')
    quantity = models.IntegerField(verbose_name='申请数量')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='总金额')
    approved_quantity = models.IntegerField(null=True, blank=True, verbose_name='批准数量')
    issued_quantity = models.IntegerField(default=0, verbose_name='已发放数量')
    remark = models.CharField(max_length=200, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '物资申领明细'
        verbose_name_plural = '物资申领明细管理'
        ordering = ['id']
    
    def __str__(self):
        return f"{self.requisition.requisition_no} - {self.material.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        if not self.total_amount:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class PurchaseOrder(models.Model):
    """
    采购订单模型
    """
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SUBMITTED', '已提交'),
        ('APPROVING', '审批中'),
        ('APPROVED', '已批准'),
        ('ORDERED', '已下单'),
        ('PARTIAL', '部分入库'),
        ('COMPLETED', '已完成'),
        ('CANCELLED', '已取消'),
    )
    
    purchase_no = models.CharField(max_length=50, unique=True, verbose_name='采购单号')
    department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                    related_name='purchase_orders', verbose_name='采购部门')
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='purchase_orders', verbose_name='采购人')
    supplier = models.CharField(max_length=200, verbose_name='供应商')
    supplier_contact = models.CharField(max_length=100, blank=True, verbose_name='供应商联系人')
    supplier_phone = models.CharField(max_length=50, blank=True, verbose_name='供应商电话')
    title = models.CharField(max_length=200, verbose_name='采购事由')
    description = models.TextField(blank=True, verbose_name='采购说明')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='总金额')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    current_approval_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, blank=True,
                                                related_name='pending_purchases', verbose_name='当前审批节点')
    expected_delivery_date = models.DateField(null=True, blank=True, verbose_name='预计到货日期')
    actual_delivery_date = models.DateField(null=True, blank=True, verbose_name='实际到货日期')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='提交时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    
    class Meta:
        verbose_name = '采购订单'
        verbose_name_plural = '采购订单管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.purchase_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.purchase_no:
            from datetime import datetime
            today = datetime.now()
            count = PurchaseOrder.objects.filter(created_at__year=today.year, 
                                                    created_at__month=today.month).count() + 1
            self.purchase_no = f"PO{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class PurchaseOrderItem(models.Model):
    """
    采购订单明细模型
    """
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE,
                                        related_name='items', verbose_name='所属采购单')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='purchase_items', verbose_name='物资')
    quantity = models.IntegerField(verbose_name='采购数量')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='总金额')
    received_quantity = models.IntegerField(default=0, verbose_name='已入库数量')
    remark = models.CharField(max_length=200, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '采购订单明细'
        verbose_name_plural = '采购订单明细管理'
        ordering = ['id']
    
    def __str__(self):
        return f"{self.purchase_order.purchase_no} - {self.material.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        if not self.total_amount:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class IssueOrder(models.Model):
    """
    物资领用单模型
    """
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SUBMITTED', '已提交'),
        ('APPROVING', '审批中'),
        ('APPROVED', '已批准'),
        ('ISSUED', '已发放'),
        ('RETURNED', '已归还'),
        ('CANCELLED', '已取消'),
    )
    
    issue_no = models.CharField(max_length=50, unique=True, verbose_name='领用单号')
    requisition = models.ForeignKey(Requisition, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='issue_orders', verbose_name='关联申领单')
    department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                    related_name='issue_orders', verbose_name='领用部门')
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='issue_orders', verbose_name='领用人')
    title = models.CharField(max_length=200, verbose_name='领用事由')
    purpose = models.TextField(blank=True, verbose_name='用途说明')
    expected_return_date = models.DateField(null=True, blank=True, verbose_name='预计归还日期')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='总金额')
    budget = models.ForeignKey(DepartmentBudget, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='issue_orders', verbose_name='关联预算')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    current_approval_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, blank=True,
                                                related_name='pending_issues', verbose_name='当前审批节点')
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='issued_orders', verbose_name='发放人')
    issued_at = models.DateTimeField(null=True, blank=True, verbose_name='发放时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '物资领用单'
        verbose_name_plural = '物资领用单管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.issue_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.issue_no:
            from datetime import datetime
            today = datetime.now()
            count = IssueOrder.objects.filter(created_at__year=today.year, 
                                                created_at__month=today.month).count() + 1
            self.issue_no = f"ISS{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class IssueOrderItem(models.Model):
    """
    物资领用明细模型
    """
    issue_order = models.ForeignKey(IssueOrder, on_delete=models.CASCADE,
                                        related_name='items', verbose_name='所属领用单')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='issue_items', verbose_name='物资')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='issue_items', verbose_name='出库位置')
    quantity = models.IntegerField(verbose_name='领用数量')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='总金额')
    return_quantity = models.IntegerField(default=0, verbose_name='已归还数量')
    expected_return_date = models.DateField(null=True, blank=True, verbose_name='预计归还日期')
    actual_return_date = models.DateField(null=True, blank=True, verbose_name='实际归还日期')
    remark = models.CharField(max_length=200, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '物资领用明细'
        verbose_name_plural = '物资领用明细管理'
        ordering = ['id']
    
    def __str__(self):
        return f"{self.issue_order.issue_no} - {self.material.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        if not self.total_amount:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class ReturnOrder(models.Model):
    """
    物资归还单模型
    """
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SUBMITTED', '已提交'),
        ('APPROVING', '审批中'),
        ('APPROVED', '已批准'),
        ('RETURNED', '已归还'),
        ('CANCELLED', '已取消'),
    )
    
    return_no = models.CharField(max_length=50, unique=True, verbose_name='归还单号')
    issue_order = models.ForeignKey(IssueOrder, on_delete=models.PROTECT,
                                        related_name='return_orders', verbose_name='关联领用单')
    department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                    related_name='return_orders', verbose_name='归还部门')
    returner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='return_orders', verbose_name='归还人')
    title = models.CharField(max_length=200, verbose_name='归还事由')
    description = models.TextField(blank=True, verbose_name='归还说明')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='总金额')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    current_approval_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, blank=True,
                                                related_name='pending_returns', verbose_name='当前审批节点')
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='received_returns', verbose_name='接收人')
    received_at = models.DateTimeField(null=True, blank=True, verbose_name='接收时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '物资归还单'
        verbose_name_plural = '物资归还单管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.return_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.return_no:
            from datetime import datetime
            today = datetime.now()
            count = ReturnOrder.objects.filter(created_at__year=today.year, 
                                                created_at__month=today.month).count() + 1
            self.return_no = f"RET{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class ReturnOrderItem(models.Model):
    """
    物资归还明细模型
    """
    return_order = models.ForeignKey(ReturnOrder, on_delete=models.CASCADE,
                                        related_name='items', verbose_name='所属归还单')
    issue_item = models.ForeignKey(IssueOrderItem, on_delete=models.PROTECT,
                                    related_name='return_items', verbose_name='关联领用明细')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='return_items', verbose_name='物资')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='return_items', verbose_name='入库位置')
    quantity = models.IntegerField(verbose_name='归还数量')
    damaged_quantity = models.IntegerField(default=0, verbose_name='损坏数量')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='总金额')
    condition = models.CharField(max_length=20, choices=[
        ('NEW', '完好如新'),
        ('GOOD', '状态良好'),
        ('FAIR', '一般状态'),
        ('DAMAGED', '有损坏'),
        ('BROKEN', '已损坏'),
    ], default='GOOD', verbose_name='物资状态')
    remark = models.CharField(max_length=200, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '物资归还明细'
        verbose_name_plural = '物资归还明细管理'
        ordering = ['id']
    
    def __str__(self):
        return f"{self.return_order.return_no} - {self.material.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        if not self.total_amount:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class TransferOrder(models.Model):
    """
    物资调拨单模型
    """
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SUBMITTED', '已提交'),
        ('APPROVING', '审批中'),
        ('APPROVED', '已批准'),
        ('TRANSFERRING', '调拨中'),
        ('COMPLETED', '已完成'),
        ('CANCELLED', '已取消'),
    )
    
    transfer_no = models.CharField(max_length=50, unique=True, verbose_name='调拨单号')
    from_department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                            related_name='outgoing_transfers', verbose_name='调出部门')
    to_department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                        related_name='incoming_transfers', verbose_name='调入部门')
    from_location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                        related_name='outgoing_transfers', verbose_name='调出位置')
    to_location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                        related_name='incoming_transfers', verbose_name='调入位置')
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='transfer_orders', verbose_name='申请人')
    title = models.CharField(max_length=200, verbose_name='调拨事由')
    reason = models.TextField(blank=True, verbose_name='调拨原因')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='总金额')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    current_approval_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, blank=True,
                                                related_name='pending_transfers', verbose_name='当前审批节点')
    transferred_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='transferred_orders', verbose_name='调拨执行人')
    transferred_at = models.DateTimeField(null=True, blank=True, verbose_name='调拨时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '物资调拨单'
        verbose_name_plural = '物资调拨单管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.transfer_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.transfer_no:
            from datetime import datetime
            today = datetime.now()
            count = TransferOrder.objects.filter(created_at__year=today.year, 
                                                    created_at__month=today.month).count() + 1
            self.transfer_no = f"TRF{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class TransferOrderItem(models.Model):
    """
    物资调拨明细模型
    """
    transfer_order = models.ForeignKey(TransferOrder, on_delete=models.CASCADE,
                                            related_name='items', verbose_name='所属调拨单')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='transfer_items', verbose_name='物资')
    quantity = models.IntegerField(verbose_name='调拨数量')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='总金额')
    remark = models.CharField(max_length=200, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '物资调拨明细'
        verbose_name_plural = '物资调拨明细管理'
        ordering = ['id']
    
    def __str__(self):
        return f"{self.transfer_order.transfer_no} - {self.material.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        if not self.total_amount:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class WriteOffOrder(models.Model):
    """
    损耗核销单模型
    """
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SUBMITTED', '已提交'),
        ('APPROVING', '审批中'),
        ('APPROVED', '已批准'),
        ('COMPLETED', '已完成'),
        ('CANCELLED', '已取消'),
    )
    
    writeoff_no = models.CharField(max_length=50, unique=True, verbose_name='核销单号')
    department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                    related_name='writeoff_orders', verbose_name='所属部门')
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='writeoff_orders', verbose_name='申请人')
    title = models.CharField(max_length=200, verbose_name='核销事由')
    reason = models.TextField(verbose_name='核销原因')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='总金额')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    current_approval_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, blank=True,
                                                related_name='pending_writeoffs', verbose_name='当前审批节点')
    executed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='executed_writeoffs', verbose_name='核销执行人')
    executed_at = models.DateTimeField(null=True, blank=True, verbose_name='核销时间')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '损耗核销单'
        verbose_name_plural = '损耗核销单管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.writeoff_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.writeoff_no:
            from datetime import datetime
            today = datetime.now()
            count = WriteOffOrder.objects.filter(created_at__year=today.year, 
                                                    created_at__month=today.month).count() + 1
            self.writeoff_no = f"WOF{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class WriteOffOrderItem(models.Model):
    """
    损耗核销明细模型
    """
    writeoff_order = models.ForeignKey(WriteOffOrder, on_delete=models.CASCADE,
                                            related_name='items', verbose_name='所属核销单')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='writeoff_items', verbose_name='物资')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='writeoff_items', verbose_name='库存位置')
    quantity = models.IntegerField(verbose_name='核销数量')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='总金额')
    reason = models.CharField(max_length=200, verbose_name='核销原因')
    condition = models.CharField(max_length=20, choices=[
        ('DAMAGED', '损坏'),
        ('EXPIRED', '过期'),
        ('LOST', '丢失'),
        ('OBSOLETE', '淘汰'),
        ('OTHER', '其他'),
    ], default='DAMAGED', verbose_name='核销类型')
    remark = models.CharField(max_length=200, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '损耗核销明细'
        verbose_name_plural = '损耗核销明细管理'
        ordering = ['id']
    
    def __str__(self):
        return f"{self.writeoff_order.writeoff_no} - {self.material.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        if not self.total_amount:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class EquipmentAllocation(models.Model):
    """
    设备分配单模型 - 用于将设备从仓库分配到教室/实验室
    """
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SUBMITTED', '已提交'),
        ('APPROVING', '审批中'),
        ('APPROVED', '已批准'),
        ('ALLOCATED', '已分配'),
        ('RETURNED', '已归还'),
        ('CANCELLED', '已取消'),
    )
    
    ALLOCATION_TYPES = (
        ('PERMANENT', '永久分配'),
        ('TEMPORARY', '临时分配'),
        ('SEMESTER', '学期分配'),
    )
    
    allocation_no = models.CharField(max_length=50, unique=True, verbose_name='分配单号')
    allocation_type = models.CharField(max_length=20, choices=ALLOCATION_TYPES, default='PERMANENT', verbose_name='分配类型')
    department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                    related_name='allocations', verbose_name='申请部门')
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='allocations', verbose_name='申请人')
    title = models.CharField(max_length=200, verbose_name='分配事由')
    purpose = models.TextField(blank=True, verbose_name='用途说明')
    
    from_location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                        related_name='outgoing_allocations', verbose_name='调出位置')
    to_classroom = models.ForeignKey('departments.Classroom', on_delete=models.PROTECT,
                                        related_name='incoming_allocations', verbose_name='目标教室')
    to_location = models.ForeignKey(StorageLocation, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='incoming_allocations', verbose_name='目标存放位置')
    
    expected_return_date = models.DateField(null=True, blank=True, verbose_name='预计归还日期（临时分配）')
    actual_return_date = models.DateField(null=True, blank=True, verbose_name='实际归还日期')
    
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='总金额')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    current_approval_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, blank=True,
                                                related_name='pending_allocations', verbose_name='当前审批节点')
    
    allocated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='allocated_orders', verbose_name='分配执行人')
    allocated_at = models.DateTimeField(null=True, blank=True, verbose_name='分配时间')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='提交时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    
    class Meta:
        verbose_name = '设备分配单'
        verbose_name_plural = '设备分配单管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.allocation_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.allocation_no:
            from datetime import datetime
            today = datetime.now()
            count = EquipmentAllocation.objects.filter(created_at__year=today.year, 
                                                        created_at__month=today.month).count() + 1
            self.allocation_no = f"ALC{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class EquipmentAllocationItem(models.Model):
    """
    设备分配明细模型
    """
    allocation = models.ForeignKey(EquipmentAllocation, on_delete=models.CASCADE,
                                        related_name='items', verbose_name='所属分配单')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='allocation_items', verbose_name='设备')
    quantity = models.IntegerField(verbose_name='分配数量')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='总金额')
    
    serial_numbers = models.TextField(blank=True, verbose_name='设备序列号列表')
    returned_quantity = models.IntegerField(default=0, verbose_name='已归还数量')
    
    remark = models.CharField(max_length=200, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '设备分配明细'
        verbose_name_plural = '设备分配明细管理'
        ordering = ['id']
    
    def __str__(self):
        return f"{self.allocation.allocation_no} - {self.material.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        if not self.total_amount:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class RepairOrder(models.Model):
    """
    维修报修单模型
    """
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SUBMITTED', '已提交'),
        ('APPROVING', '审批中'),
        ('APPROVED', '已批准'),
        ('ASSIGNED', '已派单'),
        ('IN_PROGRESS', '维修中'),
        ('PENDING_PART', '待配件'),
        ('COMPLETED', '已完成'),
        ('VERIFIED', '已验收'),
        ('CANCELLED', '已取消'),
    )
    
    URGENCY_LEVELS = (
        ('LOW', '低'),
        ('MEDIUM', '中'),
        ('HIGH', '高'),
        ('URGENT', '紧急'),
    )
    
    REPAIR_TYPES = (
        ('CORRECTIVE', '故障维修'),
        ('PREVENTIVE', '预防性维修'),
        ('UPGRADE', '升级改造'),
        ('CALIBRATION', '校准调试'),
        ('OTHER', '其他'),
    )
    
    repair_no = models.CharField(max_length=50, unique=True, verbose_name='报修单号')
    department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                    related_name='repair_orders', verbose_name='报修部门')
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='reported_repairs', verbose_name='报修人')
    title = models.CharField(max_length=200, verbose_name='报修标题')
    description = models.TextField(verbose_name='故障描述')
    
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='repair_orders', verbose_name='故障设备')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='repair_orders', verbose_name='设备位置')
    classroom = models.ForeignKey('departments.Classroom', on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='repair_orders', verbose_name='所在教室')
    
    repair_type = models.CharField(max_length=20, choices=REPAIR_TYPES, default='CORRECTIVE', verbose_name='维修类型')
    urgency = models.CharField(max_length=20, choices=URGENCY_LEVELS, default='MEDIUM', verbose_name='紧急程度')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    current_approval_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, blank=True,
                                                related_name='pending_repairs', verbose_name='当前审批节点')
    
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='assigned_repairs', verbose_name='维修人员')
    assigned_at = models.DateTimeField(null=True, blank=True, verbose_name='派单时间')
    
    diagnosis = models.TextField(blank=True, verbose_name='故障诊断')
    solution = models.TextField(blank=True, verbose_name='维修方案')
    
    estimated_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='预估费用')
    actual_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='实际费用')
    
    start_time = models.DateTimeField(null=True, blank=True, verbose_name='开始维修时间')
    end_time = models.DateTimeField(null=True, blank=True, verbose_name='完成维修时间')
    
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='verified_repairs', verbose_name='验收人')
    verified_at = models.DateTimeField(null=True, blank=True, verbose_name='验收时间')
    verification_result = models.TextField(blank=True, verbose_name='验收结果')
    
    remark = models.TextField(blank=True, verbose_name='备注')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='提交时间')
    
    class Meta:
        verbose_name = '维修报修单'
        verbose_name_plural = '维修报修单管理'
        ordering = ['-created_at', '-urgency']
    
    def __str__(self):
        return f"{self.repair_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.repair_no:
            from datetime import datetime
            today = datetime.now()
            count = RepairOrder.objects.filter(created_at__year=today.year, 
                                                created_at__month=today.month).count() + 1
            self.repair_no = f"RPR{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class RepairPart(models.Model):
    """
    维修配件使用记录模型
    """
    repair_order = models.ForeignKey(RepairOrder, on_delete=models.CASCADE,
                                        related_name='parts', verbose_name='所属维修单')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='repair_parts', verbose_name='配件')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='repair_parts', verbose_name='出库位置')
    quantity = models.IntegerField(verbose_name='使用数量')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='总金额')
    remark = models.CharField(max_length=200, blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '维修配件'
        verbose_name_plural = '维修配件管理'
        ordering = ['id']
    
    def __str__(self):
        return f"{self.repair_order.repair_no} - {self.material.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        if not self.total_amount:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class DisposalOrder(models.Model):
    """
    报废处置单模型
    """
    STATUS_CHOICES = (
        ('DRAFT', '草稿'),
        ('SUBMITTED', '已提交'),
        ('APPROVING', '审批中'),
        ('APPROVED', '已批准'),
        ('PROCESSING', '处置中'),
        ('COMPLETED', '已完成'),
        ('CANCELLED', '已取消'),
    )
    
    DISPOSAL_TYPES = (
        ('SCRAP', '报废'),
        ('DONATION', '捐赠'),
        ('SALE', '出售'),
        ('TRANSFER', '调拨'),
        ('OTHER', '其他处置'),
    )
    
    DISPOSAL_REASONS = (
        ('OBSOLETE', '技术淘汰'),
        ('DAMAGED', '损坏无法修复'),
        ('EXPIRED', '使用年限到期'),
        ('SAFETY', '安全隐患'),
        ('UPGRADE', '设备升级'),
        ('OTHER', '其他原因'),
    )
    
    disposal_no = models.CharField(max_length=50, unique=True, verbose_name='处置单号')
    department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                    related_name='disposal_orders', verbose_name='申请部门')
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name='disposal_orders', verbose_name='申请人')
    title = models.CharField(max_length=200, verbose_name='处置事由')
    
    disposal_type = models.CharField(max_length=20, choices=DISPOSAL_TYPES, default='SCRAP', verbose_name='处置类型')
    disposal_reason = models.CharField(max_length=20, choices=DISPOSAL_REASONS, default='OBSOLETE', verbose_name='处置原因')
    description = models.TextField(verbose_name='详细说明')
    
    total_quantity = models.IntegerField(default=0, verbose_name='设备总数')
    total_original_value = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='账面原值')
    total_net_value = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='账面净值')
    estimated_disposal_value = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='预估处置价值')
    actual_disposal_value = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name='实际处置收入')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='DRAFT', verbose_name='状态')
    current_approval_node = models.ForeignKey(ApprovalNode, on_delete=models.SET_NULL, null=True, blank=True,
                                                related_name='pending_disposals', verbose_name='当前审批节点')
    
    disposal_method = models.TextField(blank=True, verbose_name='处置方式')
    disposal_date = models.DateField(null=True, blank=True, verbose_name='处置日期')
    disposal_company = models.CharField(max_length=200, blank=True, verbose_name='处置单位')
    disposal_certificate = models.CharField(max_length=200, blank=True, verbose_name='处置凭证编号')
    
    executed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='executed_disposals', verbose_name='处置执行人')
    executed_at = models.DateTimeField(null=True, blank=True, verbose_name='执行时间')
    
    remark = models.TextField(blank=True, verbose_name='备注')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='提交时间')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    
    class Meta:
        verbose_name = '报废处置单'
        verbose_name_plural = '报废处置单管理'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.disposal_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.disposal_no:
            from datetime import datetime
            today = datetime.now()
            count = DisposalOrder.objects.filter(created_at__year=today.year, 
                                                    created_at__month=today.month).count() + 1
            self.disposal_no = f"DSP{today.strftime('%Y%m')}{count:04d}"
        super().save(*args, **kwargs)


class DisposalOrderItem(models.Model):
    """
    报废处置明细模型
    """
    disposal_order = models.ForeignKey(DisposalOrder, on_delete=models.CASCADE,
                                        related_name='items', verbose_name='所属处置单')
    material = models.ForeignKey(Material, on_delete=models.PROTECT,
                                    related_name='disposal_items', verbose_name='设备')
    location = models.ForeignKey(StorageLocation, on_delete=models.PROTECT,
                                    related_name='disposal_items', verbose_name='库存位置')
    quantity = models.IntegerField(verbose_name='处置数量')
    
    serial_numbers = models.TextField(blank=True, verbose_name='设备序列号列表')
    purchase_date = models.DateField(null=True, blank=True, verbose_name='购入日期')
    original_value = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='原值')
    accumulated_depreciation = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='累计折旧')
    net_value = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='净值')
    
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='处置单价')
    total_amount = models.DecimalField(max_digits=15, decimal_places=2, verbose_name='处置金额')
    
    condition = models.CharField(max_length=20, choices=[
        ('NEW', '完好如新'),
        ('GOOD', '状态良好'),
        ('FAIR', '一般状态'),
        ('DAMAGED', '有损坏'),
        ('BROKEN', '已损坏'),
    ], default='FAIR', verbose_name='设备状态')
    
    remark = models.TextField(blank=True, verbose_name='备注')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    
    class Meta:
        verbose_name = '报废处置明细'
        verbose_name_plural = '报废处置明细管理'
        ordering = ['id']
    
    def __str__(self):
        return f"{self.disposal_order.disposal_no} - {self.material.name} - {self.quantity}"
    
    def save(self, *args, **kwargs):
        if not self.total_amount and self.unit_price and self.quantity:
            self.total_amount = self.quantity * self.unit_price
        super().save(*args, **kwargs)
