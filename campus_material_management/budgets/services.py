from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.core.exceptions import ValidationError, PermissionDenied
from .models import DepartmentBudget, BudgetTransaction, BudgetWarning
from workflows.models import Requisition, IssueOrder
from notifications.models import AlertRecord


class BudgetService:
    """
    预算服务类
    """
    
    @staticmethod
    @transaction.atomic
    def reserve_budget(budget, amount, operator, reference_type=None, reference_id=None, reference_no=None, remark=''):
        """
        预留预算（申领提交时）
        使用行锁防止并发超支
        """
        if amount <= 0:
            raise ValidationError("预留金额必须大于0")
        
        budget = DepartmentBudget.objects.select_for_update().get(pk=budget.pk)
        
        available_amount = budget.get_available_amount()
        if available_amount < amount:
            raise ValidationError(f"预算不足！可用余额：¥{available_amount}，申请金额：¥{amount}")
        
        before_available = budget.get_available_amount()
        
        budget.reserved_amount = F('reserved_amount') + amount
        budget.save()
        
        budget.refresh_from_db()
        
        after_available = budget.get_available_amount()
        
        BudgetTransaction.objects.create(
            budget=budget,
            transaction_type='RESERVE',
            amount=amount,
            before_amount=before_available,
            after_amount=after_available,
            operator=operator,
            reference_type=reference_type,
            reference_id=reference_id,
            reference_no=reference_no,
            remark=remark or f'预算预留：¥{amount}',
        )
        
        BudgetService._check_budget_warning(budget, operator)
        
        return budget
    
    @staticmethod
    @transaction.atomic
    def release_budget(budget, amount, operator, reference_type=None, reference_id=None, reference_no=None, remark=''):
        """
        释放预算（申领拒绝/取消时）
        使用行锁
        """
        if amount <= 0:
            raise ValidationError("释放金额必须大于0")
        
        budget = DepartmentBudget.objects.select_for_update().get(pk=budget.pk)
        
        if budget.reserved_amount < amount:
            raise ValidationError(f"预留金额不足！当前预留：¥{budget.reserved_amount}，释放金额：¥{amount}")
        
        before_available = budget.get_available_amount()
        
        budget.reserved_amount = F('reserved_amount') - amount
        budget.save()
        
        budget.refresh_from_db()
        
        after_available = budget.get_available_amount()
        
        BudgetTransaction.objects.create(
            budget=budget,
            transaction_type='RELEASE',
            amount=amount,
            before_amount=before_available,
            after_amount=after_available,
            operator=operator,
            reference_type=reference_type,
            reference_id=reference_id,
            reference_no=reference_no,
            remark=remark or f'预算释放：¥{amount}',
        )
        
        return budget
    
    @staticmethod
    @transaction.atomic
    def use_budget(budget, amount, operator, reference_type=None, reference_id=None, reference_no=None, remark='', from_reserved=False):
        """
        使用预算（领用发放时）
        使用行锁
        """
        if amount <= 0:
            raise ValidationError("使用金额必须大于0")
        
        budget = DepartmentBudget.objects.select_for_update().get(pk=budget.pk)
        
        before_available = budget.get_available_amount()
        
        if from_reserved:
            if budget.reserved_amount < amount:
                raise ValidationError(f"预留金额不足！当前预留：¥{budget.reserved_amount}，使用金额：¥{amount}")
            
            budget.reserved_amount = F('reserved_amount') - amount
            budget.used_amount = F('used_amount') + amount
        else:
            if budget.get_available_amount() < amount:
                raise ValidationError(f"预算不足！可用余额：¥{budget.get_available_amount()}，使用金额：¥{amount}")
            
            budget.used_amount = F('used_amount') + amount
        
        budget.save()
        budget.refresh_from_db()
        
        after_available = budget.get_available_amount()
        
        BudgetTransaction.objects.create(
            budget=budget,
            transaction_type='USE',
            amount=amount,
            before_amount=before_available,
            after_amount=after_available,
            operator=operator,
            reference_type=reference_type,
            reference_id=reference_id,
            reference_no=reference_no,
            remark=remark or f'预算使用：¥{amount}',
        )
        
        BudgetService._check_budget_warning(budget, operator)
        
        return budget
    
    @staticmethod
    @transaction.atomic
    def return_budget(budget, amount, operator, reference_type=None, reference_id=None, reference_no=None, remark=''):
        """
        退回预算（物资归还时）
        使用行锁
        """
        if amount <= 0:
            raise ValidationError("退回金额必须大于0")
        
        budget = DepartmentBudget.objects.select_for_update().get(pk=budget.pk)
        
        if budget.used_amount < amount:
            raise ValidationError(f"已使用金额不足！当前已使用：¥{budget.used_amount}，退回金额：¥{amount}")
        
        before_available = budget.get_available_amount()
        
        budget.used_amount = F('used_amount') - amount
        budget.save()
        
        budget.refresh_from_db()
        
        after_available = budget.get_available_amount()
        
        BudgetTransaction.objects.create(
            budget=budget,
            transaction_type='RETURN',
            amount=amount,
            before_amount=before_available,
            after_amount=after_available,
            operator=operator,
            reference_type=reference_type,
            reference_id=reference_id,
            reference_no=reference_no,
            remark=remark or f'预算退回：¥{amount}',
        )
        
        return budget
    
    @staticmethod
    @transaction.atomic
    def adjust_budget(budget, new_total_amount, operator, remark=''):
        """
        调整预算总金额
        校验：新预算金额 >= 已使用金额
        """
        budget = DepartmentBudget.objects.select_for_update().get(pk=budget.pk)
        
        if new_total_amount < budget.used_amount:
            raise ValidationError(
                f"新预算金额（¥{new_total_amount}）不能小于已使用金额（¥{budget.used_amount}）"
            )
        
        old_total_amount = budget.total_amount
        before_available = budget.get_available_amount()
        
        budget.total_amount = new_total_amount
        budget.save()
        
        budget.refresh_from_db()
        
        after_available = budget.get_available_amount()
        
        adjustment_amount = new_total_amount - old_total_amount
        
        if adjustment_amount != 0:
            BudgetTransaction.objects.create(
                budget=budget,
                transaction_type='ADJUST',
                amount=abs(adjustment_amount),
                before_amount=before_available,
                after_amount=after_available,
                operator=operator,
                remark=remark or f'预算调整：{"增加" if adjustment_amount > 0 else "减少"} ¥{abs(adjustment_amount)}',
            )
        
        BudgetService._check_budget_warning(budget, operator)
        
        return budget
    
    @staticmethod
    def check_budget_available(budget, amount):
        """
        检查预算是否足够
        不修改数据，仅用于校验
        """
        if amount <= 0:
            return True, "金额有效"
        
        available_amount = budget.get_available_amount()
        
        if available_amount < amount:
            return False, f"预算不足！可用余额：¥{available_amount}，申请金额：¥{amount}"
        
        return True, "预算充足"
    
    @staticmethod
    def _check_budget_warning(budget, operator):
        """
        检查预算预警
        """
        usage_percentage = budget.get_usage_percentage()
        
        if usage_percentage >= budget.warning_threshold:
            existing_warning = BudgetWarning.objects.filter(
                budget=budget,
                is_resolved=False
            ).first()
            
            if not existing_warning:
                level = 'WARNING'
                if usage_percentage >= 95:
                    level = 'DANGER'
                elif usage_percentage >= 90:
                    level = 'WARNING'
                else:
                    level = 'INFO'
                
                BudgetWarning.objects.create(
                    budget=budget,
                    level=level,
                    message=f'部门 {budget.department.name} 的预算使用已达到 {usage_percentage:.2f}%，超过预警阈值 {budget.warning_threshold}%。',
                    usage_percentage=usage_percentage,
                    is_resolved=False,
                )
                
                AlertRecord.objects.create(
                    type='BUDGET_WARNING' if usage_percentage < 100 else 'BUDGET_OVER',
                    severity='DANGER' if usage_percentage >= 95 else 'WARNING',
                    title=f'预算预警：{budget.department.name}',
                    message=f'部门 {budget.department.name} 的 {budget.year} 年度预算使用已达到 {usage_percentage:.2f}%。\n'
                            f'预算总额：¥{budget.total_amount}\n'
                            f'已使用：¥{budget.used_amount}\n'
                            f'已预留：¥{budget.reserved_amount}\n'
                            f'可用余额：¥{budget.get_available_amount()}\n'
                            f'预警阈值：{budget.warning_threshold}%',
                    department=budget.department,
                    responsible_person=budget.department.manager if budget.department else None,
                    reference_type='DepartmentBudget',
                    reference_id=budget.id,
                )


class RequisitionBudgetService:
    """
    申领单预算服务类
    """
    
    @staticmethod
    @transaction.atomic
    def on_requisition_submit(requisition, user):
        """
        申领单提交时的预算处理
        1. 校验预算是否足够
        2. 预留预算
        3. 记录预算变动
        """
        if not requisition.budget:
            return True, "无关联预算"
        
        if requisition.total_amount <= 0:
            return True, "申领金额为0，无需预算处理"
        
        is_available, message = BudgetService.check_budget_available(
            requisition.budget, requisition.total_amount
        )
        
        if not is_available:
            return False, message
        
        try:
            BudgetService.reserve_budget(
                budget=requisition.budget,
                amount=requisition.total_amount,
                operator=user,
                reference_type='Requisition',
                reference_id=requisition.id,
                reference_no=requisition.requisition_no,
                remark=f'申领单 {requisition.requisition_no} 提交，预留预算'
            )
            return True, "预算预留成功"
        except ValidationError as e:
            return False, str(e)
    
    @staticmethod
    @transaction.atomic
    def on_requisition_approve(requisition, approver, is_approved):
        """
        申领单审批通过/拒绝时的预算处理
        - 拒绝时：释放预留预算
        - 通过时：不处理（领用时才真正使用预算）
        """
        if not requisition.budget:
            return
        
        if not is_approved:
            try:
                BudgetService.release_budget(
                    budget=requisition.budget,
                    amount=requisition.total_amount,
                    operator=approver,
                    reference_type='Requisition',
                    reference_id=requisition.id,
                    reference_no=requisition.requisition_no,
                    remark=f'申领单 {requisition.requisition_no} 被拒绝，释放预算'
                )
            except ValidationError:
                pass
    
    @staticmethod
    @transaction.atomic
    def on_requisition_cancel(requisition, user):
        """
        申领单取消时的预算处理
        释放预留预算
        """
        if not requisition.budget:
            return
        
        if requisition.status not in ['SUBMITTED', 'APPROVING']:
            return
        
        try:
            BudgetService.release_budget(
                budget=requisition.budget,
                amount=requisition.total_amount,
                operator=user,
                reference_type='Requisition',
                reference_id=requisition.id,
                reference_no=requisition.requisition_no,
                remark=f'申领单 {requisition.requisition_no} 取消，释放预算'
            )
        except ValidationError:
            pass


class IssueOrderBudgetService:
    """
    领用单预算服务类
    """
    
    @staticmethod
    @transaction.atomic
    def on_issue_issued(issue_order, operator):
        """
        领用单发放时的预算处理
        1. 计算领用总金额
        2. 从预留转为使用（如果关联申领单）
        3. 或直接使用预算
        4. 记录预算变动
        """
        if not issue_order.budget:
            return True, "无关联预算"
        
        total_amount = issue_order.total_amount
        if total_amount <= 0:
            return True, "领用金额为0，无需预算处理"
        
        from_reserved = False
        if issue_order.requisition:
            from_reserved = True
        
        try:
            BudgetService.use_budget(
                budget=issue_order.budget,
                amount=total_amount,
                operator=operator,
                reference_type='IssueOrder',
                reference_id=issue_order.id,
                reference_no=issue_order.issue_no,
                remark=f'领用单 {issue_order.issue_no} 发放，使用预算',
                from_reserved=from_reserved
            )
            return True, "预算使用成功"
        except ValidationError as e:
            return False, str(e)


class ReturnOrderBudgetService:
    """
    归还单预算服务类
    """
    
    @staticmethod
    @transaction.atomic
    def on_return_completed(return_order, operator):
        """
        归还单完成时的预算处理
        退回预算
        """
        if not return_order.issue_order or not return_order.issue_order.budget:
            return
        
        for item in return_order.items.all():
            if item.issue_item and item.quantity > 0:
                return_amount = item.quantity * item.unit_price
                
                try:
                    BudgetService.return_budget(
                        budget=return_order.issue_order.budget,
                        amount=return_amount,
                        operator=operator,
                        reference_type='ReturnOrder',
                        reference_id=return_order.id,
                        reference_no=return_order.return_no,
                        remark=f'归还单 {return_order.return_no} 完成，退回预算'
                    )
                except ValidationError:
                    pass


class BudgetQueryService:
    """
    预算查询服务类
    """
    
    @staticmethod
    def get_budgets_with_filters(department_id=None, year=None, usage_status=None, 
                                   min_usage_percentage=None, max_usage_percentage=None,
                                   page=1, page_size=20):
        """
        分页查询预算列表，支持筛选
        """
        query = DepartmentBudget.objects.select_related('department', 'category', 'created_by', 'approved_by')
        
        if department_id:
            query = query.filter(department_id=department_id)
        
        if year:
            query = query.filter(year=year)
        
        if usage_status == 'normal':
            query = query.filter(used_amount__lt=F('total_amount') * 0.8)
        elif usage_status == 'warning':
            query = query.filter(used_amount__gte=F('total_amount') * 0.8, used_amount__lt=F('total_amount'))
        elif usage_status == 'over':
            query = query.filter(used_amount__gte=F('total_amount'))
        
        if min_usage_percentage is not None:
            query = query.filter(used_amount * 100 >= F('total_amount') * min_usage_percentage)
        
        if max_usage_percentage is not None:
            query = query.filter(used_amount * 100 < F('total_amount') * max_usage_percentage)
        
        total = query.count()
        
        start = (page - 1) * page_size
        end = start + page_size
        budgets = query[start:end]
        
        return {
            'total': total,
            'page': page,
            'page_size': page_size,
            'total_pages': (total + page_size - 1) // page_size,
            'results': [
                {
                    'id': budget.id,
                    'department': {
                        'id': budget.department.id,
                        'name': budget.department.name,
                        'code': budget.department.code,
                    } if budget.department else None,
                    'category': {
                        'id': budget.category.id,
                        'name': budget.category.name,
                    } if budget.category else None,
                    'year': budget.year,
                    'total_amount': float(budget.total_amount),
                    'used_amount': float(budget.used_amount),
                    'reserved_amount': float(budget.reserved_amount),
                    'available_amount': float(budget.get_available_amount()),
                    'usage_percentage': round(budget.get_usage_percentage(), 2),
                    'warning_threshold': float(budget.warning_threshold),
                    'is_warning': budget.is_warning(),
                    'is_over_budget': budget.is_over_budget(),
                    'status': budget.get_status_display(),
                    'status_code': budget.status,
                    'created_at': budget.created_at,
                    'updated_at': budget.updated_at,
                }
                for budget in budgets
            ]
        }
    
    @staticmethod
    def get_budget_warnings_with_filters(budget_id=None, department_id=None, year=None, 
                                          level=None, is_resolved=None,
                                          page=1, page_size=20):
        """
        分页查询预算预警列表，支持筛选
        """
        query = BudgetWarning.objects.select_related('budget', 'budget__department', 'resolved_by')
        
        if budget_id:
            query = query.filter(budget_id=budget_id)
        
        if department_id:
            query = query.filter(budget__department_id=department_id)
        
        if year:
            query = query.filter(budget__year=year)
        
        if level:
            query = query.filter(level=level)
        
        if is_resolved is not None:
            query = query.filter(is_resolved=is_resolved)
        
        total = query.count()
        
        start = (page - 1) * page_size
        end = start + page_size
        warnings = query[start:end]
        
        return {
            'total': total,
            'page': page,
            'page_size': page_size,
            'total_pages': (total + page_size - 1) // page_size,
            'results': [
                {
                    'id': warning.id,
                    'budget': {
                        'id': warning.budget.id,
                        'department_name': warning.budget.department.name if warning.budget.department else None,
                        'year': warning.budget.year,
                    },
                    'level': warning.get_level_display(),
                    'level_code': warning.level,
                    'message': warning.message,
                    'usage_percentage': float(warning.usage_percentage),
                    'is_resolved': warning.is_resolved,
                    'resolved_by': {
                        'id': warning.resolved_by.id,
                        'name': warning.resolved_by.get_full_name(),
                    } if warning.resolved_by else None,
                    'resolved_at': warning.resolved_at,
                    'resolved_remark': warning.resolved_remark,
                    'created_at': warning.created_at,
                }
                for warning in warnings
            ]
        }
    
    @staticmethod
    def get_budget_transactions(budget_id=None, transaction_type=None, 
                                start_date=None, end_date=None,
                                page=1, page_size=20):
        """
        分页查询预算变动记录
        """
        query = BudgetTransaction.objects.select_related('budget', 'budget__department', 'operator')
        
        if budget_id:
            query = query.filter(budget_id=budget_id)
        
        if transaction_type:
            query = query.filter(transaction_type=transaction_type)
        
        if start_date:
            query = query.filter(created_at__gte=start_date)
        
        if end_date:
            query = query.filter(created_at__lte=end_date)
        
        total = query.count()
        
        start = (page - 1) * page_size
        end = start + page_size
        transactions = query[start:end]
        
        return {
            'total': total,
            'page': page,
            'page_size': page_size,
            'total_pages': (total + page_size - 1) // page_size,
            'results': [
                {
                    'id': tx.id,
                    'budget': {
                        'id': tx.budget.id,
                        'department_name': tx.budget.department.name if tx.budget.department else None,
                        'year': tx.budget.year,
                    },
                    'transaction_type': tx.get_transaction_type_display(),
                    'transaction_type_code': tx.transaction_type,
                    'amount': float(tx.amount),
                    'before_amount': float(tx.before_amount),
                    'after_amount': float(tx.after_amount),
                    'operator': {
                        'id': tx.operator.id,
                        'name': tx.operator.get_full_name(),
                    } if tx.operator else None,
                    'reference_type': tx.reference_type,
                    'reference_id': tx.reference_id,
                    'reference_no': tx.reference_no,
                    'remark': tx.remark,
                    'created_at': tx.created_at,
                }
                for tx in transactions
            ]
        }
