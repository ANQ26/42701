from django.contrib import admin
from .models import (
    ApprovalFlow, ApprovalNode, ApprovalRecord,
    Requisition, RequisitionItem,
    PurchaseOrder, PurchaseOrderItem,
    IssueOrder, IssueOrderItem,
    ReturnOrder, ReturnOrderItem,
    TransferOrder, TransferOrderItem,
    WriteOffOrder, WriteOffOrderItem,
    EquipmentAllocation, EquipmentAllocationItem,
    RepairOrder, RepairPart,
    DisposalOrder, DisposalOrderItem,
)


class ApprovalFlowAdmin(admin.ModelAdmin):
    """
    审批流程管理界面
    """
    list_display = ('name', 'type', 'is_active', 'created_at', 'updated_at')
    list_filter = ('type', 'is_active')
    search_fields = ('name', 'description')
    ordering = ('type', 'name')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('name', 'type', 'is_active')}),
        ('详细信息', {'fields': ('description',)}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class ApprovalNodeAdmin(admin.ModelAdmin):
    """
    审批节点管理界面
    """
    list_display = ('flow', 'order', 'name', 'approval_type', 'is_final', 'auto_approve_amount')
    list_filter = ('flow', 'approval_type', 'is_final')
    search_fields = ('name', 'approver_roles')
    ordering = ('flow', 'order')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('flow', 'order', 'name', 'approval_type')}),
        ('审批配置', {'fields': ('approver_roles', 'approvers', 'auto_approve_amount')}),
        ('其他配置', {'fields': ('is_final',)}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )
    filter_horizontal = ('approvers',)


class ApprovalRecordAdmin(admin.ModelAdmin):
    """
    审批记录管理界面
    """
    list_display = ('flow_instance_type', 'flow_instance_id', 'node', 'approver', 
                    'result', 'approved_at', 'created_at')
    list_filter = ('result', 'node__flow', 'created_at')
    search_fields = ('flow_instance_type', 'approver__username', 'comment')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'approved_at')
    
    fieldsets = (
        (None, {'fields': ('flow_instance_type', 'flow_instance_id', 'node', 'approver')}),
        ('审批结果', {'fields': ('result', 'comment', 'transferred_to', 'approved_at')}),
        ('时间信息', {'fields': ('created_at',)}),
    )


class RequisitionItemInline(admin.TabularInline):
    model = RequisitionItem
    extra = 1
    fields = ('material', 'quantity', 'unit_price', 'total_amount', 'approved_quantity', 'issued_quantity', 'remark')
    readonly_fields = ('total_amount',)


class RequisitionAdmin(admin.ModelAdmin):
    """
    物资申领单管理界面
    """
    list_display = ('requisition_no', 'department', 'applicant', 'title', 'total_amount', 
                    'status', 'is_budget_warning', 'is_over_budget', 'created_at')
    list_filter = ('status', 'department', 'is_budget_warning', 'is_over_budget', 'created_at')
    search_fields = ('requisition_no', 'title', 'purpose', 'applicant__username')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'submitted_at', 'completed_at')
    inlines = [RequisitionItemInline]
    
    fieldsets = (
        (None, {'fields': ('requisition_no', 'department', 'applicant', 'title', 'purpose')}),
        ('金额与预算', {'fields': ('total_amount', 'budget', 'is_budget_warning', 'is_over_budget')}),
        ('状态信息', {'fields': ('status', 'current_approval_node')}),
        ('时间信息', {'fields': ('created_at', 'updated_at', 'submitted_at', 'completed_at')}),
    )


class PurchaseOrderItemInline(admin.TabularInline):
    model = PurchaseOrderItem
    extra = 1
    fields = ('material', 'quantity', 'unit_price', 'total_amount', 'received_quantity', 'remark')
    readonly_fields = ('total_amount',)


class PurchaseOrderAdmin(admin.ModelAdmin):
    """
    采购订单管理界面
    """
    list_display = ('purchase_no', 'department', 'applicant', 'title', 'supplier', 
                    'total_amount', 'status', 'created_at')
    list_filter = ('status', 'department', 'created_at')
    search_fields = ('purchase_no', 'title', 'supplier', 'applicant__username')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'submitted_at', 'completed_at')
    inlines = [PurchaseOrderItemInline]
    
    fieldsets = (
        (None, {'fields': ('purchase_no', 'department', 'applicant', 'title', 'description')}),
        ('供应商信息', {'fields': ('supplier', 'supplier_contact', 'supplier_phone')}),
        ('金额信息', {'fields': ('total_amount',)}),
        ('状态与时间', {'fields': ('status', 'current_approval_node', 'expected_delivery_date', 'actual_delivery_date')}),
        ('时间戳', {'fields': ('created_at', 'updated_at', 'submitted_at', 'completed_at')}),
    )


class IssueOrderItemInline(admin.TabularInline):
    model = IssueOrderItem
    extra = 1
    fields = ('material', 'location', 'quantity', 'unit_price', 'total_amount', 
              'return_quantity', 'expected_return_date', 'actual_return_date', 'remark')
    readonly_fields = ('total_amount',)


class IssueOrderAdmin(admin.ModelAdmin):
    """
    物资领用单管理界面
    """
    list_display = ('issue_no', 'department', 'recipient', 'title', 'total_amount', 
                    'status', 'expected_return_date', 'created_at')
    list_filter = ('status', 'department', 'created_at')
    search_fields = ('issue_no', 'title', 'purpose', 'recipient__username')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'issued_at')
    inlines = [IssueOrderItemInline]
    
    fieldsets = (
        (None, {'fields': ('issue_no', 'requisition', 'department', 'recipient', 'title', 'purpose')}),
        ('金额与预算', {'fields': ('total_amount', 'budget')}),
        ('归还信息', {'fields': ('expected_return_date',)}),
        ('状态信息', {'fields': ('status', 'current_approval_node', 'issued_by', 'issued_at')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class ReturnOrderItemInline(admin.TabularInline):
    model = ReturnOrderItem
    extra = 1
    fields = ('issue_item', 'material', 'location', 'quantity', 'damaged_quantity', 
              'unit_price', 'total_amount', 'condition', 'remark')
    readonly_fields = ('total_amount',)


class ReturnOrderAdmin(admin.ModelAdmin):
    """
    物资归还单管理界面
    """
    list_display = ('return_no', 'issue_order', 'department', 'returner', 'title', 
                    'total_amount', 'status', 'created_at')
    list_filter = ('status', 'department', 'created_at')
    search_fields = ('return_no', 'title', 'description', 'returner__username')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'received_at')
    inlines = [ReturnOrderItemInline]
    
    fieldsets = (
        (None, {'fields': ('return_no', 'issue_order', 'department', 'returner', 'title', 'description')}),
        ('金额信息', {'fields': ('total_amount',)}),
        ('状态信息', {'fields': ('status', 'current_approval_node', 'received_by', 'received_at')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class TransferOrderItemInline(admin.TabularInline):
    model = TransferOrderItem
    extra = 1
    fields = ('material', 'quantity', 'unit_price', 'total_amount', 'remark')
    readonly_fields = ('total_amount',)


class TransferOrderAdmin(admin.ModelAdmin):
    """
    物资调拨单管理界面
    """
    list_display = ('transfer_no', 'from_department', 'to_department', 'from_location', 
                    'to_location', 'applicant', 'title', 'total_amount', 'status', 'created_at')
    list_filter = ('status', 'from_department', 'to_department', 'created_at')
    search_fields = ('transfer_no', 'title', 'reason', 'applicant__username')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'transferred_at')
    inlines = [TransferOrderItemInline]
    
    fieldsets = (
        (None, {'fields': ('transfer_no', 'applicant', 'title', 'reason')}),
        ('调拨信息', {'fields': ('from_department', 'to_department', 'from_location', 'to_location')}),
        ('金额信息', {'fields': ('total_amount',)}),
        ('状态信息', {'fields': ('status', 'current_approval_node', 'transferred_by', 'transferred_at')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class WriteOffOrderItemInline(admin.TabularInline):
    model = WriteOffOrderItem
    extra = 1
    fields = ('material', 'location', 'quantity', 'unit_price', 'total_amount', 
              'reason', 'condition', 'remark')
    readonly_fields = ('total_amount',)


class WriteOffOrderAdmin(admin.ModelAdmin):
    """
    损耗核销单管理界面
    """
    list_display = ('writeoff_no', 'department', 'applicant', 'title', 'total_amount', 
                    'status', 'created_at')
    list_filter = ('status', 'department', 'created_at')
    search_fields = ('writeoff_no', 'title', 'reason', 'applicant__username')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'executed_at')
    inlines = [WriteOffOrderItemInline]
    
    fieldsets = (
        (None, {'fields': ('writeoff_no', 'department', 'applicant', 'title', 'reason')}),
        ('金额信息', {'fields': ('total_amount',)}),
        ('状态信息', {'fields': ('status', 'current_approval_node', 'executed_by', 'executed_at')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class EquipmentAllocationItemInline(admin.TabularInline):
    model = EquipmentAllocationItem
    extra = 1
    fields = ('material', 'quantity', 'unit_price', 'total_amount', 'serial_numbers', 'returned_quantity', 'remark')
    readonly_fields = ('total_amount',)


class EquipmentAllocationAdmin(admin.ModelAdmin):
    """
    设备分配单管理界面
    """
    list_display = ('allocation_no', 'allocation_type', 'department', 'applicant', 'title',
                    'from_location', 'to_classroom', 'total_amount', 'status', 'created_at')
    list_filter = ('status', 'allocation_type', 'department', 'to_classroom', 'created_at')
    search_fields = ('allocation_no', 'title', 'purpose', 'applicant__username')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'submitted_at', 'completed_at', 'allocated_at')
    inlines = [EquipmentAllocationItemInline]
    
    fieldsets = (
        (None, {'fields': ('allocation_no', 'allocation_type', 'department', 'applicant', 'title', 'purpose')}),
        ('分配信息', {'fields': ('from_location', 'to_classroom', 'to_location')}),
        ('归还信息', {'fields': ('expected_return_date', 'actual_return_date')}),
        ('金额信息', {'fields': ('total_amount',)}),
        ('状态信息', {'fields': ('status', 'current_approval_node', 'allocated_by', 'allocated_at')}),
        ('时间戳', {'fields': ('created_at', 'updated_at', 'submitted_at', 'completed_at')}),
    )


class RepairPartInline(admin.TabularInline):
    model = RepairPart
    extra = 1
    fields = ('material', 'location', 'quantity', 'unit_price', 'total_amount', 'remark')
    readonly_fields = ('total_amount',)


class RepairOrderAdmin(admin.ModelAdmin):
    """
    维修报修单管理界面
    """
    list_display = ('repair_no', 'department', 'reporter', 'title', 'material',
                    'repair_type', 'urgency', 'status', 'assigned_to', 'created_at')
    list_filter = ('status', 'repair_type', 'urgency', 'department', 'classroom', 'created_at')
    search_fields = ('repair_no', 'title', 'description', 'diagnosis', 'reporter__username')
    ordering = ('-created_at', '-urgency')
    readonly_fields = ('created_at', 'updated_at', 'submitted_at', 'assigned_at', 'start_time', 'end_time', 'verified_at')
    inlines = [RepairPartInline]
    
    fieldsets = (
        (None, {'fields': ('repair_no', 'department', 'reporter', 'title', 'description')}),
        ('设备信息', {'fields': ('material', 'location', 'classroom')}),
        ('维修类型', {'fields': ('repair_type', 'urgency')}),
        ('诊断与方案', {'fields': ('diagnosis', 'solution')}),
        ('费用信息', {'fields': ('estimated_cost', 'actual_cost')}),
        ('状态信息', {'fields': ('status', 'current_approval_node', 'assigned_to', 'assigned_at')}),
        ('时间信息', {'fields': ('start_time', 'end_time')}),
        ('验收信息', {'fields': ('verified_by', 'verified_at', 'verification_result')}),
        ('备注', {'fields': ('remark',)}),
        ('时间戳', {'fields': ('created_at', 'updated_at', 'submitted_at')}),
    )


class DisposalOrderItemInline(admin.TabularInline):
    model = DisposalOrderItem
    extra = 1
    fields = ('material', 'location', 'quantity', 'serial_numbers', 'purchase_date',
              'original_value', 'accumulated_depreciation', 'net_value',
              'unit_price', 'total_amount', 'condition', 'remark')
    readonly_fields = ('total_amount',)


class DisposalOrderAdmin(admin.ModelAdmin):
    """
    报废处置单管理界面
    """
    list_display = ('disposal_no', 'disposal_type', 'disposal_reason', 'department', 'applicant',
                    'title', 'total_quantity', 'total_net_value', 'status', 'created_at')
    list_filter = ('status', 'disposal_type', 'disposal_reason', 'department', 'created_at')
    search_fields = ('disposal_no', 'title', 'description', 'applicant__username')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'submitted_at', 'completed_at', 'executed_at')
    inlines = [DisposalOrderItemInline]
    
    fieldsets = (
        (None, {'fields': ('disposal_no', 'disposal_type', 'disposal_reason', 'department', 'applicant', 'title', 'description')}),
        ('数量与金额', {'fields': ('total_quantity', 'total_original_value', 'total_net_value',
                                    'estimated_disposal_value', 'actual_disposal_value')}),
        ('处置信息', {'fields': ('disposal_method', 'disposal_date', 'disposal_company', 'disposal_certificate')}),
        ('状态信息', {'fields': ('status', 'current_approval_node', 'executed_by', 'executed_at')}),
        ('备注', {'fields': ('remark',)}),
        ('时间戳', {'fields': ('created_at', 'updated_at', 'submitted_at', 'completed_at')}),
    )


admin.site.register(ApprovalFlow, ApprovalFlowAdmin)
admin.site.register(ApprovalNode, ApprovalNodeAdmin)
admin.site.register(ApprovalRecord, ApprovalRecordAdmin)
admin.site.register(Requisition, RequisitionAdmin)
admin.site.register(PurchaseOrder, PurchaseOrderAdmin)
admin.site.register(IssueOrder, IssueOrderAdmin)
admin.site.register(ReturnOrder, ReturnOrderAdmin)
admin.site.register(TransferOrder, TransferOrderAdmin)
admin.site.register(WriteOffOrder, WriteOffOrderAdmin)
admin.site.register(EquipmentAllocation, EquipmentAllocationAdmin)
admin.site.register(RepairOrder, RepairOrderAdmin)
admin.site.register(DisposalOrder, DisposalOrderAdmin)
