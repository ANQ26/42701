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
