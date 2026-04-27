from django.db import transaction
from django.utils import timezone
from django.core.exceptions import PermissionDenied, ValidationError
from .models import (
    Requisition, RequisitionItem,
    PurchaseOrder, PurchaseOrderItem,
    IssueOrder, IssueOrderItem,
    ReturnOrder, ReturnOrderItem,
    TransferOrder, TransferOrderItem,
    WriteOffOrder, WriteOffOrderItem,
    ApprovalFlow, ApprovalNode, ApprovalRecord,
)
from inventory.models import InventoryRecord, InventoryTransaction, InventoryFlowTrace
from budgets.models import DepartmentBudget, BudgetTransaction
from notifications.models import Message, TodoItem, AlertRecord


class WorkflowService:
    """
    工作流服务类
    """
    
    @staticmethod
    def get_approval_flow(flow_type, department=None):
        """
        获取指定类型的审批流程
        """
        try:
            if department:
                flow = ApprovalFlow.objects.filter(
                    type=flow_type,
                    is_active=True,
                    department=department
                ).first()
                if flow:
                    return flow
            return ApprovalFlow.objects.filter(
                type=flow_type,
                is_active=True,
                department__isnull=True
            ).first()
        except ApprovalFlow.DoesNotExist:
            return None
    
    @staticmethod
    def get_next_approval_node(flow, current_node=None):
        """
        获取下一个审批节点
        """
        if not current_node:
            return flow.nodes.filter(order=1).first()
        
        return flow.nodes.filter(order__gt=current_node.order).order_by('order').first()
    
    @staticmethod
    def create_approval_record(flow_instance, node, approver):
        """
        创建审批记录
        """
        return ApprovalRecord.objects.create(
            flow_instance_type=flow_instance.__class__.__name__,
            flow_instance_id=flow_instance.id,
            node=node,
            approver=approver,
            result='PENDING',
        )


class RequisitionService:
    """
    物资申领服务类
    """
    
    @staticmethod
    @transaction.atomic
    def create_requisition(department, applicant, title, purpose, items, budget=None):
        """
        创建物资申领单
        """
        requisition = Requisition.objects.create(
            department=department,
            applicant=applicant,
            title=title,
            purpose=purpose,
            budget=budget,
            status='DRAFT',
        )
        
        total_amount = 0
        for item_data in items:
            material = item_data['material']
            quantity = item_data['quantity']
            unit_price = material.unit_price
            total_item = quantity * unit_price
            total_amount += total_item
            
            RequisitionItem.objects.create(
                requisition=requisition,
                material=material,
                quantity=quantity,
                unit_price=unit_price,
                total_amount=total_item,
                remark=item_data.get('remark', ''),
            )
        
        requisition.total_amount = total_amount
        requisition.save()
        
        if budget:
            RequisitionService._check_budget_warning(requisition, budget)
        
        return requisition
    
    @staticmethod
    def _check_budget_warning(requisition, budget):
        """
        检查预算预警
        """
        available = budget.get_available_amount()
        usage_percentage = budget.get_usage_percentage()
        
        if requisition.total_amount > available:
            requisition.is_over_budget = True
            requisition.is_budget_warning = True
        elif usage_percentage + (requisition.total_amount / budget.total_amount * 100) >= budget.warning_threshold:
            requisition.is_budget_warning = True
        
        requisition.save()
    
    @staticmethod
    @transaction.atomic
    def submit_requisition(requisition, user):
        """
        提交申领单
        """
        if requisition.status != 'DRAFT':
            raise ValidationError("只能提交草稿状态的申领单")
        
        if requisition.applicant != user and not user.is_dept_admin():
            raise PermissionDenied("您没有权限提交此申领单")
        
        flow = WorkflowService.get_approval_flow('REQUISITION', requisition.department)
        if flow:
            next_node = WorkflowService.get_next_approval_node(flow)
            requisition.current_approval_node = next_node
            requisition.status = 'APPROVING'
            
            approvers = RequisitionService._get_approvers(next_node, requisition)
            for approver in approvers:
                WorkflowService.create_approval_record(requisition, next_node, approver)
                
                TodoItem.objects.create(
                    type='APPROVAL',
                    title=f'待审批：{requisition.requisition_no}',
                    description=f'申领单 {requisition.requisition_no} 等待您的审批：{requisition.title}',
                    assignee=approver,
                    priority='HIGH' if requisition.is_over_budget else 'MEDIUM',
                    status='PENDING',
                    due_date=timezone.now() + timezone.timedelta(days=3),
                    reference_type='Requisition',
                    reference_id=requisition.id,
                    reference_no=requisition.requisition_no,
                )
                
                Message.objects.create(
                    type='APPROVAL',
                    channel='IN_APP',
                    recipient=approver,
                    subject='新的审批待处理',
                    content=f'您有一个新的审批待处理：\n申领单编号：{requisition.requisition_no}\n标题：{requisition.title}\n申请人：{requisition.applicant.get_full_name()}\n总金额：¥{requisition.total_amount}',
                    priority='HIGH' if requisition.is_over_budget else 'MEDIUM',
                    is_popup=True,
                    reference_type='Requisition',
                    reference_id=requisition.id,
                    reference_no=requisition.requisition_no,
                )
        else:
            requisition.status = 'APPROVED'
        
        requisition.submitted_at = timezone.now()
        requisition.save()
        
        if requisition.budget:
            BudgetTransaction.objects.create(
                budget=requisition.budget,
                transaction_type='RESERVE',
                amount=requisition.total_amount,
                before_amount=requisition.budget.get_available_amount(),
                after_amount=requisition.budget.get_available_amount() - requisition.total_amount,
                operator=user,
                reference_type='Requisition',
                reference_id=requisition.id,
                reference_no=requisition.requisition_no,
                remark='申领单提交，预留预算',
            )
            
            requisition.budget.reserved_amount += requisition.total_amount
            requisition.budget.save()
        
        return requisition
    
    @staticmethod
    def _get_approvers(node, requisition):
        """
        获取审批人列表
        """
        approvers = list(node.approvers.all())
        
        if not approvers and node.approver_roles:
            from django.contrib.auth import get_user_model
            User = get_user_model()
            roles = [role.strip() for role in node.approver_roles.split(',')]
            approvers = list(User.objects.filter(role__in=roles))
        
        if not approvers:
            if requisition.department.manager:
                approvers = [requisition.department.manager]
        
        return approvers
    
    @staticmethod
    @transaction.atomic
    def approve_requisition(requisition, approver, comment='', is_approved=True):
        """
        审批申领单
        """
        if requisition.status != 'APPROVING':
            raise ValidationError("此申领单不在审批中状态")
        
        current_node = requisition.current_approval_node
        if not current_node:
            raise ValidationError("当前没有审批节点")
        
        approval_record = ApprovalRecord.objects.filter(
            flow_instance_type='Requisition',
            flow_instance_id=requisition.id,
            node=current_node,
            approver=approver,
            result='PENDING',
        ).first()
        
        if not approval_record:
            raise PermissionDenied("您没有权限审批此申领单")
        
        approval_record.result = 'APPROVED' if is_approved else 'REJECTED'
        approval_record.comment = comment
        approval_record.approved_at = timezone.now()
        approval_record.save()
        
        todo_item = TodoItem.objects.filter(
            reference_type='Requisition',
            reference_id=requisition.id,
            assignee=approver,
            status='PENDING',
        ).first()
        if todo_item:
            todo_item.status = 'COMPLETED'
            todo_item.progress = 100
            todo_item.completed_by = approver
            todo_item.completed_at = timezone.now()
            todo_item.result = '已通过' if is_approved else '已拒绝'
            todo_item.save()
        
        if not is_approved:
            requisition.status = 'REJECTED'
            requisition.save()
            
            if requisition.budget:
                available_before = requisition.budget.get_available_amount()
                requisition.budget.reserved_amount -= requisition.total_amount
                requisition.budget.save()
                
                BudgetTransaction.objects.create(
                    budget=requisition.budget,
                    transaction_type='RELEASE',
                    amount=requisition.total_amount,
                    before_amount=available_before,
                    after_amount=requisition.budget.get_available_amount(),
                    operator=approver,
                    reference_type='Requisition',
                    reference_id=requisition.id,
                    reference_no=requisition.requisition_no,
                    remark='申领单被拒绝，释放预算',
                )
            
            Message.objects.create(
                type='APPROVAL',
                channel='IN_APP',
                recipient=requisition.applicant,
                subject='申领单被拒绝',
                content=f'您的申领单 {requisition.requisition_no} 已被拒绝。\n审批人：{approver.get_full_name()}\n审批意见：{comment}',
                priority='HIGH',
                is_popup=True,
                reference_type='Requisition',
                reference_id=requisition.id,
                reference_no=requisition.requisition_no,
            )
            return requisition
        
        all_approved = ApprovalRecord.objects.filter(
            flow_instance_type='Requisition',
            flow_instance_id=requisition.id,
            node=current_node,
        ).exclude(result='APPROVED').count() == 0
        
        if all_approved:
            next_node = WorkflowService.get_next_approval_node(current_node.flow, current_node)
            
            if next_node:
                requisition.current_approval_node = next_node
                
                approvers = RequisitionService._get_approvers(next_node, requisition)
                for next_approver in approvers:
                    WorkflowService.create_approval_record(requisition, next_node, next_approver)
                    
                    TodoItem.objects.create(
                        type='APPROVAL',
                        title=f'待审批：{requisition.requisition_no}',
                        description=f'申领单 {requisition.requisition_no} 等待您的审批：{requisition.title}',
                        assignee=next_approver,
                        priority='HIGH' if requisition.is_over_budget else 'MEDIUM',
                        status='PENDING',
                        due_date=timezone.now() + timezone.timedelta(days=3),
                        reference_type='Requisition',
                        reference_id=requisition.id,
                        reference_no=requisition.requisition_no,
                    )
                    
                    Message.objects.create(
                        type='APPROVAL',
                        channel='IN_APP',
                        recipient=next_approver,
                        subject='新的审批待处理',
                        content=f'您有一个新的审批待处理：\n申领单编号：{requisition.requisition_no}\n标题：{requisition.title}',
                        priority='HIGH' if requisition.is_over_budget else 'MEDIUM',
                        is_popup=True,
                        reference_type='Requisition',
                        reference_id=requisition.id,
                        reference_no=requisition.requisition_no,
                    )
            else:
                requisition.status = 'APPROVED'
                requisition.current_approval_node = None
                
                Message.objects.create(
                    type='APPROVAL',
                    channel='IN_APP',
                    recipient=requisition.applicant,
                    subject='申领单已批准',
                    content=f'您的申领单 {requisition.requisition_no} 已通过审批。\n标题：{requisition.title}\n总金额：¥{requisition.total_amount}\n请前往领用物资。',
                    priority='MEDIUM',
                    is_popup=True,
                    reference_type='Requisition',
                    reference_id=requisition.id,
                    reference_no=requisition.requisition_no,
                )
        
        requisition.save()
        return requisition
    
    @staticmethod
    @transaction.atomic
    def cancel_requisition(requisition, user, reason=''):
        """
        取消申领单
        """
        if requisition.status not in ['DRAFT', 'SUBMITTED', 'APPROVING']:
            raise ValidationError("无法取消此状态的申领单")
        
        if requisition.applicant != user and not user.is_dept_admin():
            raise PermissionDenied("您没有权限取消此申领单")
        
        requisition.status = 'WITHDRAWN'
        requisition.save()
        
        if requisition.budget and requisition.status in ['SUBMITTED', 'APPROVING']:
            available_before = requisition.budget.get_available_amount()
            requisition.budget.reserved_amount -= requisition.total_amount
            requisition.budget.save()
            
            BudgetTransaction.objects.create(
                budget=requisition.budget,
                transaction_type='RELEASE',
                amount=requisition.total_amount,
                before_amount=available_before,
                after_amount=requisition.budget.get_available_amount(),
                operator=user,
                reference_type='Requisition',
                reference_id=requisition.id,
                reference_no=requisition.requisition_no,
                remark='申领单取消，释放预算',
            )
        
        return requisition


class InventoryService:
    """
    库存服务类
    """
    
    @staticmethod
    @transaction.atomic
    def create_purchase_receipt(purchase_order, items, operator):
        """
        采购入库
        """
        if purchase_order.status not in ['APPROVED', 'ORDERED', 'PARTIAL']:
            raise ValidationError("此采购单状态不允许入库")
        
        total_received = 0
        for item_data in items:
            purchase_item = item_data['purchase_item']
            quantity = item_data['quantity']
            location = item_data['location']
            unit_price = purchase_item.unit_price
            total_amount = quantity * unit_price
            
            inventory_record, created = InventoryRecord.objects.get_or_create(
                material=purchase_item.material,
                location=location,
                defaults={'quantity': 0, 'min_stock': purchase_item.material.min_stock, 'max_stock': purchase_item.material.max_stock}
            )
            
            before_quantity = inventory_record.quantity
            inventory_record.quantity += quantity
            inventory_record.save()
            
            InventoryTransaction.objects.create(
                transaction_type='PURCHASE_IN',
                material=purchase_item.material,
                location=location,
                quantity=quantity,
                before_quantity=before_quantity,
                after_quantity=inventory_record.quantity,
                unit_price=unit_price,
                total_amount=total_amount,
                operator=operator,
                department=purchase_order.department,
                reference_type='PurchaseOrder',
                reference_id=purchase_order.id,
                reference_no=purchase_order.purchase_no,
                remark=f'采购单 {purchase_order.purchase_no} 入库',
            )
            
            InventoryFlowTrace.objects.create(
                material=purchase_item.material,
                flow_type='PURCHASE_IN',
                quantity=quantity,
                to_location=location,
                to_department=purchase_order.department,
                operator=operator,
                reference_type='PurchaseOrder',
                reference_id=purchase_order.id,
                reference_no=purchase_order.purchase_no,
                unit_price=unit_price,
                total_amount=total_amount,
                before_quantity=before_quantity,
                after_quantity=inventory_record.quantity,
                remark=f'采购入库',
            )
            
            purchase_item.received_quantity += quantity
            purchase_item.save()
            total_received += quantity
        
        purchase_order.status = 'COMPLETED' if purchase_order.items.filter(
            received_quantity__lt=models.F('quantity')
        ).count() == 0 else 'PARTIAL'
        purchase_order.actual_delivery_date = timezone.now().date()
        if purchase_order.status == 'COMPLETED':
            purchase_order.completed_at = timezone.now()
        purchase_order.save()
        
        for item in purchase_order.items.all():
            material = item.material
            total_stock = material.get_total_stock()
            
            if total_stock <= material.min_stock:
                AlertRecord.objects.create(
                    type='INVENTORY_LOW',
                    severity='WARNING',
                    title=f'库存不足预警：{material.name}',
                    message=f'物资 {material.name}（{material.code}）当前库存为 {total_stock}，低于最低库存预警值 {material.min_stock}。',
                    department=purchase_order.department,
                    reference_type='Material',
                    reference_id=material.id,
                )
            elif material.max_stock > 0 and total_stock >= material.max_stock:
                AlertRecord.objects.create(
                    type='INVENTORY_HIGH',
                    severity='INFO',
                    title=f'库存过量预警：{material.name}',
                    message=f'物资 {material.name}（{material.code}）当前库存为 {total_stock}，超过最高库存限制 {material.max_stock}。',
                    department=purchase_order.department,
                    reference_type='Material',
                    reference_id=material.id,
                )
        
        return purchase_order
    
    @staticmethod
    @transaction.atomic
    def create_issue(issue_order, operator):
        """
        物资领用出库
        """
        if issue_order.status != 'APPROVED':
            raise ValidationError("此领用单状态不允许出库")
        
        for item in issue_order.items.all():
            inventory_record = InventoryRecord.objects.filter(
                material=item.material,
                location=item.location
            ).first()
            
            if not inventory_record or inventory_record.quantity < item.quantity:
                raise ValidationError(f"物资 {item.material.name} 在位置 {item.location.name} 的库存不足")
            
            before_quantity = inventory_record.quantity
            inventory_record.quantity -= item.quantity
            inventory_record.save()
            
            InventoryTransaction.objects.create(
                transaction_type='ISSUE_OUT',
                material=item.material,
                location=item.location,
                quantity=item.quantity,
                before_quantity=before_quantity,
                after_quantity=inventory_record.quantity,
                unit_price=item.unit_price,
                total_amount=item.total_amount,
                operator=operator,
                department=issue_order.department,
                reference_type='IssueOrder',
                reference_id=issue_order.id,
                reference_no=issue_order.issue_no,
                remark=f'领用单 {issue_order.issue_no} 出库',
            )
            
            InventoryFlowTrace.objects.create(
                material=item.material,
                flow_type='ISSUE_OUT',
                quantity=item.quantity,
                from_location=item.location,
                from_department=issue_order.department,
                operator=operator,
                reference_type='IssueOrder',
                reference_id=issue_order.id,
                reference_no=issue_order.issue_no,
                unit_price=item.unit_price,
                total_amount=item.total_amount,
                before_quantity=before_quantity,
                after_quantity=inventory_record.quantity,
                remark=f'领用出库，领用人：{issue_order.recipient.get_full_name()}',
            )
            
            total_stock = item.material.get_total_stock()
            if total_stock <= item.material.min_stock:
                AlertRecord.objects.create(
                    type='INVENTORY_LOW',
                    severity='WARNING',
                    title=f'库存不足预警：{item.material.name}',
                    message=f'物资 {item.material.name}（{item.material.code}）当前库存为 {total_stock}，低于最低库存预警值 {item.material.min_stock}。',
                    department=issue_order.department,
                    reference_type='Material',
                    reference_id=item.material.id,
                )
        
        if issue_order.budget:
            available_before = issue_order.budget.get_available_amount()
            
            if issue_order.requisition:
                issue_order.budget.reserved_amount -= issue_order.total_amount
            
            issue_order.budget.used_amount += issue_order.total_amount
            issue_order.budget.save()
            
            BudgetTransaction.objects.create(
                budget=issue_order.budget,
                transaction_type='USE',
                amount=issue_order.total_amount,
                before_amount=available_before,
                after_amount=issue_order.budget.get_available_amount(),
                operator=operator,
                reference_type='IssueOrder',
                reference_id=issue_order.id,
                reference_no=issue_order.issue_no,
                remark='领用单出库，使用预算',
            )
            
            if issue_order.budget.is_warning():
                AlertRecord.objects.create(
                    type='BUDGET_WARNING',
                    severity='WARNING',
                    title=f'预算预警：{issue_order.department.name}',
                    message=f'部门 {issue_order.department.name} 的预算使用已达到 {issue_order.budget.get_usage_percentage():.2f}%，超过预警阈值 {issue_order.budget.warning_threshold}%。',
                    department=issue_order.department,
                    reference_type='DepartmentBudget',
                    reference_id=issue_order.budget.id,
                )
            
            if issue_order.budget.is_over_budget():
                AlertRecord.objects.create(
                    type='BUDGET_OVER',
                    severity='DANGER',
                    title=f'预算超支：{issue_order.department.name}',
                    message=f'部门 {issue_order.department.name} 的预算已超支！可用余额：¥{issue_order.budget.get_available_amount()}。',
                    department=issue_order.department,
                    reference_type='DepartmentBudget',
                    reference_id=issue_order.budget.id,
                )
        
        issue_order.status = 'ISSUED'
        issue_order.issued_by = operator
        issue_order.issued_at = timezone.now()
        issue_order.save()
        
        return issue_order
    
    @staticmethod
    @transaction.atomic
    def create_return(return_order, operator):
        """
        物资归还入库
        """
        if return_order.status != 'APPROVED':
            raise ValidationError("此归还单状态不允许入库")
        
        for item in return_order.items.all():
            inventory_record, created = InventoryRecord.objects.get_or_create(
                material=item.material,
                location=item.location,
                defaults={'quantity': 0}
            )
            
            before_quantity = inventory_record.quantity
            inventory_record.quantity += item.quantity
            inventory_record.save()
            
            InventoryTransaction.objects.create(
                transaction_type='RETURN_IN',
                material=item.material,
                location=item.location,
                quantity=item.quantity,
                before_quantity=before_quantity,
                after_quantity=inventory_record.quantity,
                unit_price=item.unit_price,
                total_amount=item.total_amount,
                operator=operator,
                department=return_order.department,
                reference_type='ReturnOrder',
                reference_id=return_order.id,
                reference_no=return_order.return_no,
                remark=f'归还单 {return_order.return_no} 入库',
            )
            
            InventoryFlowTrace.objects.create(
                material=item.material,
                flow_type='RETURN_IN',
                quantity=item.quantity,
                to_location=item.location,
                to_department=return_order.department,
                operator=operator,
                reference_type='ReturnOrder',
                reference_id=return_order.id,
                reference_no=return_order.return_no,
                unit_price=item.unit_price,
                total_amount=item.total_amount,
                before_quantity=before_quantity,
                after_quantity=inventory_record.quantity,
                remark=f'归还入库，归还人：{return_order.returner.get_full_name()}',
            )
            
            issue_item = item.issue_item
            if issue_item:
                issue_item.return_quantity += item.quantity
                issue_item.actual_return_date = timezone.now().date()
                issue_item.save()
                
                if issue_item.issue_order.budget:
                    return_amount = item.quantity * item.unit_price
                    available_before = return_order.issue_order.budget.get_available_amount()
                    return_order.issue_order.budget.used_amount -= return_amount
                    return_order.issue_order.budget.save()
                    
                    BudgetTransaction.objects.create(
                        budget=return_order.issue_order.budget,
                        transaction_type='RETURN',
                        amount=return_amount,
                        before_amount=available_before,
                        after_amount=return_order.issue_order.budget.get_available_amount(),
                        operator=operator,
                        reference_type='ReturnOrder',
                        reference_id=return_order.id,
                        reference_no=return_order.return_no,
                        remark='物资归还，退回预算',
                    )
        
        return_order.status = 'RETURNED'
        return_order.received_by = operator
        return_order.received_at = timezone.now()
        return_order.save()
        
        if return_order.issue_order:
            all_returned = return_order.issue_order.items.filter(
                return_quantity__lt=models.F('quantity')
            ).count() == 0
            if all_returned:
                return_order.issue_order.status = 'RETURNED'
                return_order.issue_order.save()
        
        return return_order
    
    @staticmethod
    @transaction.atomic
    def create_transfer(transfer_order, operator):
        """
        物资调拨
        """
        if transfer_order.status != 'APPROVED':
            raise ValidationError("此调拨单状态不允许执行")
        
        for item in transfer_order.items.all():
            from_inventory = InventoryRecord.objects.filter(
                material=item.material,
                location=transfer_order.from_location
            ).first()
            
            if not from_inventory or from_inventory.quantity < item.quantity:
                raise ValidationError(f"物资 {item.material.name} 在调出位置的库存不足")
            
            to_inventory, created = InventoryRecord.objects.get_or_create(
                material=item.material,
                location=transfer_order.to_location,
                defaults={'quantity': 0}
            )
            
            from_before = from_inventory.quantity
            from_inventory.quantity -= item.quantity
            from_inventory.save()
            
            to_before = to_inventory.quantity
            to_inventory.quantity += item.quantity
            to_inventory.save()
            
            InventoryTransaction.objects.create(
                transaction_type='TRANSFER_OUT',
                material=item.material,
                location=transfer_order.from_location,
                quantity=item.quantity,
                before_quantity=from_before,
                after_quantity=from_inventory.quantity,
                unit_price=item.unit_price,
                total_amount=item.total_amount,
                operator=operator,
                department=transfer_order.from_department,
                reference_type='TransferOrder',
                reference_id=transfer_order.id,
                reference_no=transfer_order.transfer_no,
                remark=f'调拨单 {transfer_order.transfer_no} 调出',
            )
            
            InventoryTransaction.objects.create(
                transaction_type='TRANSFER_IN',
                material=item.material,
                location=transfer_order.to_location,
                quantity=item.quantity,
                before_quantity=to_before,
                after_quantity=to_inventory.quantity,
                unit_price=item.unit_price,
                total_amount=item.total_amount,
                operator=operator,
                department=transfer_order.to_department,
                reference_type='TransferOrder',
                reference_id=transfer_order.id,
                reference_no=transfer_order.transfer_no,
                remark=f'调拨单 {transfer_order.transfer_no} 调入',
            )
            
            InventoryFlowTrace.objects.create(
                material=item.material,
                flow_type='TRANSFER_OUT',
                quantity=item.quantity,
                from_location=transfer_order.from_location,
                from_department=transfer_order.from_department,
                operator=operator,
                reference_type='TransferOrder',
                reference_id=transfer_order.id,
                reference_no=transfer_order.transfer_no,
                unit_price=item.unit_price,
                total_amount=item.total_amount,
                before_quantity=from_before,
                after_quantity=from_inventory.quantity,
                remark=f'调拨调出至 {transfer_order.to_location.name}',
            )
            
            InventoryFlowTrace.objects.create(
                material=item.material,
                flow_type='TRANSFER_IN',
                quantity=item.quantity,
                to_location=transfer_order.to_location,
                to_department=transfer_order.to_department,
                operator=operator,
                reference_type='TransferOrder',
                reference_id=transfer_order.id,
                reference_no=transfer_order.transfer_no,
                unit_price=item.unit_price,
                total_amount=item.total_amount,
                before_quantity=to_before,
                after_quantity=to_inventory.quantity,
                remark=f'调拨调入自 {transfer_order.from_location.name}',
            )
        
        transfer_order.status = 'COMPLETED'
        transfer_order.transferred_by = operator
        transfer_order.transferred_at = timezone.now()
        transfer_order.save()
        
        return transfer_order
    
    @staticmethod
    @transaction.atomic
    def create_writeoff(writeoff_order, operator):
        """
        损耗核销
        """
        if writeoff_order.status != 'APPROVED':
            raise ValidationError("此核销单状态不允许执行")
        
        for item in writeoff_order.items.all():
            inventory_record = InventoryRecord.objects.filter(
                material=item.material,
                location=item.location
            ).first()
            
            if not inventory_record or inventory_record.quantity < item.quantity:
                raise ValidationError(f"物资 {item.material.name} 在位置的库存不足")
            
            before_quantity = inventory_record.quantity
            inventory_record.quantity -= item.quantity
            inventory_record.save()
            
            InventoryTransaction.objects.create(
                transaction_type='WRITEOFF',
                material=item.material,
                location=item.location,
                quantity=item.quantity,
                before_quantity=before_quantity,
                after_quantity=inventory_record.quantity,
                unit_price=item.unit_price,
                total_amount=item.total_amount,
                operator=operator,
                department=writeoff_order.department,
                reference_type='WriteOffOrder',
                reference_id=writeoff_order.id,
                reference_no=writeoff_order.writeoff_no,
                remark=f'核销单 {writeoff_order.writeoff_no}，原因：{item.reason}',
            )
            
            InventoryFlowTrace.objects.create(
                material=item.material,
                flow_type='WRITEOFF',
                quantity=item.quantity,
                from_location=item.location,
                from_department=writeoff_order.department,
                operator=operator,
                reference_type='WriteOffOrder',
                reference_id=writeoff_order.id,
                reference_no=writeoff_order.writeoff_no,
                unit_price=item.unit_price,
                total_amount=item.total_amount,
                before_quantity=before_quantity,
                after_quantity=inventory_record.quantity,
                remark=f'损耗核销，原因：{item.reason}',
            )
        
        writeoff_order.status = 'COMPLETED'
        writeoff_order.executed_by = operator
        writeoff_order.executed_at = timezone.now()
        writeoff_order.save()
        
        return writeoff_order
