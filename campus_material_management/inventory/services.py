from django.db import transaction
from django.utils import timezone
from django.db.models import F, Sum
from .models import InventoryRecord, InventoryTransaction, InventoryFlowTrace
from .check_models import (
    InventoryCheckPlan, InventoryCheckRecord, InventoryAdjustment
)
from materials.models import Material, MaterialCategory
from departments.models import Department
from notifications.models import Message, TodoItem, AlertRecord


class InventoryCheckService:
    """
    库存盘点服务类
    """
    
    @staticmethod
    @transaction.atomic
    def create_check_plan(name, check_type, planned_date, created_by, 
                           department=None, location=None, category=None, 
                           deadline_date=None, responsible_person=None, description=''):
        """
        创建盘点计划
        """
        plan = InventoryCheckPlan.objects.create(
            name=name,
            check_type=check_type,
            department=department,
            location=location,
            category=category,
            planned_date=planned_date,
            deadline_date=deadline_date,
            description=description,
            status='DRAFT',
            created_by=created_by,
            responsible_person=responsible_person,
        )
        
        return plan
    
    @staticmethod
    @transaction.atomic
    def generate_check_records(plan):
        """
        生成盘点记录
        """
        if plan.status != 'DRAFT':
            raise ValidationError("只能为草稿状态的盘点计划生成记录")
        
        inventory_query = InventoryRecord.objects.select_related('material', 'location')
        
        if plan.department:
            inventory_query = inventory_query.filter(location__department=plan.department)
        
        if plan.location:
            inventory_query = inventory_query.filter(location=plan.location)
        
        if plan.category:
            inventory_query = inventory_query.filter(material__category=plan.category)
        
        for inventory_record in inventory_query:
            InventoryCheckRecord.objects.create(
                plan=plan,
                material=inventory_record.material,
                location=inventory_record.location,
                expected_quantity=inventory_record.quantity,
                unit_price=inventory_record.material.unit_price,
                status='PENDING',
            )
        
        plan.status = 'SCHEDULED'
        plan.save()
        
        if plan.responsible_person:
            TodoItem.objects.create(
                type='INVENTORY',
                title=f'盘点任务：{plan.name}',
                description=f'您有一个新的盘点任务：{plan.name}\n计划日期：{plan.planned_date}\n截止日期：{plan.deadline_date}',
                assignee=plan.responsible_person,
                priority='MEDIUM',
                status='PENDING',
                due_date=plan.deadline_date if plan.deadline_date else plan.planned_date,
                reference_type='InventoryCheckPlan',
                reference_id=plan.id,
                reference_no=plan.plan_no,
            )
            
            Message.objects.create(
                type='TASK',
                channel='IN_APP',
                recipient=plan.responsible_person,
                subject='新的盘点任务分配',
                content=f'您有一个新的盘点任务：\n任务名称：{plan.name}\n计划编号：{plan.plan_no}\n计划日期：{plan.planned_date}\n截止日期：{plan.deadline_date}',
                priority='MEDIUM',
                is_popup=True,
                reference_type='InventoryCheckPlan',
                reference_id=plan.id,
                reference_no=plan.plan_no,
            )
        
        return plan
    
    @staticmethod
    @transaction.atomic
    def start_check(plan, operator):
        """
        开始盘点
        """
        if plan.status != 'SCHEDULED':
            raise ValidationError("只能开始已计划的盘点任务")
        
        plan.status = 'IN_PROGRESS'
        plan.started_at = timezone.now()
        plan.save()
        
        check_records = plan.check_records.all()
        for record in check_records:
            record.status = 'IN_PROGRESS'
            record.save()
        
        return plan
    
    @staticmethod
    @transaction.atomic
    def submit_check_record(check_record, actual_quantity, checker, remark=''):
        """
        提交盘点记录
        """
        if check_record.status not in ['PENDING', 'IN_PROGRESS']:
            raise ValidationError("此盘点记录无法提交")
        
        check_record.actual_quantity = actual_quantity
        check_record.checker = checker
        check_record.checked_at = timezone.now()
        check_record.remark = remark
        check_record.status = 'COMPLETED'
        check_record.save()
        
        plan = check_record.plan
        all_completed = plan.check_records.filter(
            status__in=['PENDING', 'IN_PROGRESS']
        ).count() == 0
        
        if all_completed:
            plan.status = 'COMPLETED'
            plan.completed_at = timezone.now()
            plan.save()
            
            InventoryCheckService._generate_check_report(plan)
        
        return check_record
    
    @staticmethod
    def _generate_check_report(plan):
        """
        生成盘点报告
        """
        check_records = plan.check_records.all()
        
        total_items = check_records.count()
        profit_items = check_records.filter(difference__gt=0).count()
        loss_items = check_records.filter(difference__lt=0).count()
        normal_items = check_records.filter(difference=0).count()
        
        total_profit_quantity = check_records.filter(difference__gt=0).aggregate(
            total=Sum('difference')
        )['total'] or 0
        total_loss_quantity = check_records.filter(difference__lt=0).aggregate(
            total=Sum('difference')
        )['total'] or 0
        
        total_profit_amount = check_records.filter(difference_amount__gt=0).aggregate(
            total=Sum('difference_amount')
        )['total'] or 0
        total_loss_amount = check_records.filter(difference_amount__lt=0).aggregate(
            total=Sum('difference_amount')
        )['total'] or 0
        
        if total_loss_quantity < 0 or total_loss_amount < 0:
            AlertRecord.objects.create(
                type='INVENTORY_LOW' if total_loss_quantity < 0 else 'INVENTORY_HIGH',
                severity='WARNING' if abs(total_loss_amount) < 10000 else 'DANGER',
                title=f'盘点差异预警：{plan.name}',
                message=f'盘点计划 {plan.name}（{plan.plan_no}）完成，发现差异：\n'
                        f'盘盈数量：{total_profit_quantity}，金额：¥{total_profit_amount}\n'
                        f'盘亏数量：{abs(total_loss_quantity)}，金额：¥{abs(total_loss_amount)}\n'
                        f'盘盈品种数：{profit_items}，盘亏品种数：{loss_items}',
                department=plan.department,
                reference_type='InventoryCheckPlan',
                reference_id=plan.id,
                reference_no=plan.plan_no,
            )
    
    @staticmethod
    @transaction.atomic
    def confirm_check_record(check_record, confirmed_by, confirmed_quantity=None, remark=''):
        """
        确认盘点记录
        """
        if check_record.status != 'COMPLETED':
            raise ValidationError("只能确认已完成的盘点记录")
        
        if confirmed_quantity is not None:
            check_record.actual_quantity = confirmed_quantity
            check_record.difference = confirmed_quantity - check_record.expected_quantity
            check_record.difference_amount = check_record.difference * check_record.unit_price
        
        check_record.confirmed_by = confirmed_by
        check_record.confirmed_at = timezone.now()
        check_record.status = 'CONFIRMED'
        if remark:
            check_record.remark = remark
        check_record.save()
        
        return check_record
    
    @staticmethod
    @transaction.atomic
    def create_inventory_adjustment(check_record, adjustment_type, reason, created_by):
        """
        创建库存调整单（盘盈盘亏）
        """
        if check_record.status != 'CONFIRMED':
            raise ValidationError("只能为已确认的盘点记录创建调整单")
        
        if check_record.difference == 0:
            raise ValidationError("该盘点记录无差异，无需调整")
        
        if adjustment_type == 'PROFIT' and check_record.difference <= 0:
            raise ValidationError("盘盈调整只能针对盘盈记录")
        
        if adjustment_type == 'LOSS' and check_record.difference >= 0:
            raise ValidationError("盘亏调整只能针对盘亏记录")
        
        adjustment = InventoryAdjustment.objects.create(
            check_record=check_record,
            check_plan=check_record.plan,
            adjustment_type=adjustment_type,
            material=check_record.material,
            location=check_record.location,
            quantity=abs(check_record.difference),
            unit_price=check_record.unit_price,
            total_amount=abs(check_record.difference_amount),
            reason=reason,
            status='DRAFT',
            created_by=created_by,
        )
        
        return adjustment
    
    @staticmethod
    @transaction.atomic
    def execute_inventory_adjustment(adjustment, operator):
        """
        执行库存调整
        """
        if adjustment.status != 'APPROVED':
            raise ValidationError("只能执行已批准的调整单")
        
        inventory_record = InventoryRecord.objects.filter(
            material=adjustment.material,
            location=adjustment.location
        ).first()
        
        if not inventory_record:
            if adjustment.adjustment_type == 'PROFIT':
                inventory_record = InventoryRecord.objects.create(
                    material=adjustment.material,
                    location=adjustment.location,
                    quantity=0,
                    min_stock=adjustment.material.min_stock,
                    max_stock=adjustment.material.max_stock,
                )
            else:
                raise ValidationError("库存记录不存在")
        
        before_quantity = inventory_record.quantity
        
        if adjustment.adjustment_type == 'PROFIT':
            inventory_record.quantity += adjustment.quantity
            transaction_type = 'ADJUST_IN'
            flow_type = 'ADJUST_IN'
        else:
            if inventory_record.quantity < adjustment.quantity:
                raise ValidationError("库存数量不足，无法执行盘亏调整")
            inventory_record.quantity -= adjustment.quantity
            transaction_type = 'ADJUST_OUT'
            flow_type = 'ADJUST_OUT'
        
        inventory_record.save()
        
        InventoryTransaction.objects.create(
            transaction_type=transaction_type,
            material=adjustment.material,
            location=adjustment.location,
            quantity=adjustment.quantity,
            before_quantity=before_quantity,
            after_quantity=inventory_record.quantity,
            unit_price=adjustment.unit_price,
            total_amount=adjustment.total_amount,
            operator=operator,
            reference_type='InventoryAdjustment',
            reference_id=adjustment.id,
            reference_no=adjustment.adjustment_no,
            remark=f'盘点调整：{adjustment.reason}',
        )
        
        InventoryFlowTrace.objects.create(
            material=adjustment.material,
            flow_type=flow_type,
            quantity=adjustment.quantity,
            to_location=adjustment.location if adjustment.adjustment_type == 'PROFIT' else None,
            from_location=adjustment.location if adjustment.adjustment_type == 'LOSS' else None,
            operator=operator,
            reference_type='InventoryAdjustment',
            reference_id=adjustment.id,
            reference_no=adjustment.adjustment_no,
            unit_price=adjustment.unit_price,
            total_amount=adjustment.total_amount,
            before_quantity=before_quantity,
            after_quantity=inventory_record.quantity,
            remark=f'盘点调整：{adjustment.reason}',
        )
        
        adjustment.status = 'COMPLETED'
        adjustment.executed_by = operator
        adjustment.executed_at = timezone.now()
        adjustment.save()
        
        return adjustment


class InventoryReportService:
    """
    库存报表服务类
    """
    
    @staticmethod
    def get_inventory_status_report(department=None, location=None, category=None):
        """
        获取库存状态报表
        """
        query = InventoryRecord.objects.select_related('material', 'location')
        
        if department:
            query = query.filter(location__department=department)
        
        if location:
            query = query.filter(location=location)
        
        if category:
            query = query.filter(material__category=category)
        
        report_data = []
        for record in query:
            material = record.material
            location_obj = record.location
            
            report_data.append({
                'material_code': material.code,
                'material_name': material.name,
                'category': material.category.name if material.category else '',
                'specification': material.specification,
                'unit': material.unit,
                'location': location_obj.name,
                'quantity': record.quantity,
                'unit_price': material.unit_price,
                'total_value': record.quantity * material.unit_price,
                'min_stock': record.min_stock,
                'max_stock': record.max_stock,
                'is_low_stock': record.is_low_stock(),
                'is_high_stock': record.is_high_stock(),
                'last_counted_at': record.last_counted_at,
            })
        
        return report_data
    
    @staticmethod
    def get_inventory_flow_report(material=None, department=None, start_date=None, end_date=None, flow_type=None):
        """
        获取库存流向报表
        """
        query = InventoryFlowTrace.objects.select_related('material', 'from_location', 'to_location', 
                                                           'from_department', 'to_department', 'operator')
        
        if material:
            query = query.filter(material=material)
        
        if department:
            query = query.filter(models.Q(from_department=department) | models.Q(to_department=department))
        
        if start_date:
            query = query.filter(created_at__gte=start_date)
        
        if end_date:
            query = query.filter(created_at__lte=end_date)
        
        if flow_type:
            query = query.filter(flow_type=flow_type)
        
        report_data = []
        for trace in query:
            report_data.append({
                'material_code': trace.material.code,
                'material_name': trace.material.name,
                'flow_type': trace.get_flow_type_display(),
                'quantity': trace.quantity,
                'unit_price': trace.unit_price,
                'total_amount': trace.total_amount,
                'from_location': trace.from_location.name if trace.from_location else '',
                'to_location': trace.to_location.name if trace.to_location else '',
                'from_department': trace.from_department.name if trace.from_department else '',
                'to_department': trace.to_department.name if trace.to_department else '',
                'operator': trace.operator.get_full_name() if trace.operator else '',
                'reference_type': trace.reference_type,
                'reference_no': trace.reference_no,
                'before_quantity': trace.before_quantity,
                'after_quantity': trace.after_quantity,
                'remark': trace.remark,
                'created_at': trace.created_at,
            })
        
        return report_data
    
    @staticmethod
    def get_check_report(plan):
        """
        获取盘点报告
        """
        check_records = plan.check_records.all()
        
        total_items = check_records.count()
        profit_items = check_records.filter(difference__gt=0).count()
        loss_items = check_records.filter(difference__lt=0).count()
        normal_items = check_records.filter(difference=0).count()
        
        total_expected_quantity = check_records.aggregate(total=Sum('expected_quantity'))['total'] or 0
        total_actual_quantity = check_records.aggregate(total=Sum('actual_quantity'))['total'] or 0
        total_profit_quantity = check_records.filter(difference__gt=0).aggregate(total=Sum('difference'))['total'] or 0
        total_loss_quantity = check_records.filter(difference__lt=0).aggregate(total=Sum('difference'))['total'] or 0
        
        total_expected_amount = sum(
            record.expected_quantity * record.unit_price 
            for record in check_records
        )
        total_actual_amount = sum(
            (record.actual_quantity or 0) * record.unit_price 
            for record in check_records
        )
        total_profit_amount = check_records.filter(difference_amount__gt=0).aggregate(
            total=Sum('difference_amount')
        )['total'] or 0
        total_loss_amount = check_records.filter(difference_amount__lt=0).aggregate(
            total=Sum('difference_amount')
        )['total'] or 0
        
        profit_records = []
        loss_records = []
        normal_records = []
        
        for record in check_records:
            record_data = {
                'material_code': record.material.code,
                'material_name': record.material.name,
                'location': record.location.name,
                'expected_quantity': record.expected_quantity,
                'actual_quantity': record.actual_quantity,
                'difference': record.difference,
                'unit_price': record.unit_price,
                'difference_amount': record.difference_amount,
                'status': record.get_status_display(),
                'checker': record.checker.get_full_name() if record.checker else '',
                'checked_at': record.checked_at,
                'remark': record.remark,
            }
            
            if record.difference > 0:
                profit_records.append(record_data)
            elif record.difference < 0:
                loss_records.append(record_data)
            else:
                normal_records.append(record_data)
        
        return {
            'plan_info': {
                'plan_no': plan.plan_no,
                'name': plan.name,
                'check_type': plan.get_check_type_display(),
                'department': plan.department.name if plan.department else '',
                'location': plan.location.name if plan.location else '',
                'category': plan.category.name if plan.category else '',
                'planned_date': plan.planned_date,
                'deadline_date': plan.deadline_date,
                'started_at': plan.started_at,
                'completed_at': plan.completed_at,
                'status': plan.get_status_display(),
                'created_by': plan.created_by.get_full_name() if plan.created_by else '',
                'responsible_person': plan.responsible_person.get_full_name() if plan.responsible_person else '',
            },
            'summary': {
                'total_items': total_items,
                'normal_items': normal_items,
                'profit_items': profit_items,
                'loss_items': loss_items,
                'total_expected_quantity': total_expected_quantity,
                'total_actual_quantity': total_actual_quantity,
                'total_profit_quantity': total_profit_quantity,
                'total_loss_quantity': abs(total_loss_quantity),
                'total_expected_amount': total_expected_amount,
                'total_actual_amount': total_actual_amount,
                'total_profit_amount': total_profit_amount,
                'total_loss_amount': abs(total_loss_amount),
                'net_difference_quantity': total_profit_quantity + total_loss_quantity,
                'net_difference_amount': total_profit_amount + total_loss_amount,
            },
            'profit_records': profit_records,
            'loss_records': loss_records,
            'normal_records': normal_records,
        }


class InventoryAlertService:
    """
    库存预警服务类
    """
    
    @staticmethod
    def check_low_stock_alerts():
        """
        检查库存不足预警
        """
        low_stock_items = InventoryRecord.objects.select_related('material', 'location').filter(
            quantity__lte=F('min_stock')
        )
        
        for inventory in low_stock_items:
            existing_alert = AlertRecord.objects.filter(
                type='INVENTORY_LOW',
                reference_type='InventoryRecord',
                reference_id=inventory.id,
                is_resolved=False,
            ).first()
            
            if not existing_alert:
                AlertRecord.objects.create(
                    type='INVENTORY_LOW',
                    severity='WARNING' if inventory.quantity > 0 else 'DANGER',
                    title=f'库存不足预警：{inventory.material.name}',
                    message=f'物资 {inventory.material.name}（{inventory.material.code}）\n'
                            f'位置：{inventory.location.name}\n'
                            f'当前库存：{inventory.quantity}\n'
                            f'最低库存：{inventory.min_stock}\n'
                            f'请及时补充库存。',
                    department=inventory.location.department,
                    responsible_person=inventory.location.manager,
                    reference_type='InventoryRecord',
                    reference_id=inventory.id,
                )
                
                if inventory.location.manager:
                    Message.objects.create(
                        type='ALERT',
                        channel='IN_APP',
                        recipient=inventory.location.manager,
                        subject=f'库存不足预警：{inventory.material.name}',
                        content=f'物资 {inventory.material.name}（{inventory.material.code}）库存不足。\n'
                                f'位置：{inventory.location.name}\n'
                                f'当前库存：{inventory.quantity}\n'
                                f'最低库存：{inventory.min_stock}',
                        priority='HIGH' if inventory.quantity == 0 else 'MEDIUM',
                        is_popup=True,
                        reference_type='InventoryRecord',
                        reference_id=inventory.id,
                    )
    
    @staticmethod
    def check_high_stock_alerts():
        """
        检查库存过量预警
        """
        high_stock_items = InventoryRecord.objects.select_related('material', 'location').filter(
            max_stock__gt=0,
            quantity__gte=F('max_stock')
        )
        
        for inventory in high_stock_items:
            existing_alert = AlertRecord.objects.filter(
                type='INVENTORY_HIGH',
                reference_type='InventoryRecord',
                reference_id=inventory.id,
                is_resolved=False,
            ).first()
            
            if not existing_alert:
                AlertRecord.objects.create(
                    type='INVENTORY_HIGH',
                    severity='INFO',
                    title=f'库存过量预警：{inventory.material.name}',
                    message=f'物资 {inventory.material.name}（{inventory.material.code}）\n'
                            f'位置：{inventory.location.name}\n'
                            f'当前库存：{inventory.quantity}\n'
                            f'最高库存：{inventory.max_stock}\n'
                            f'请考虑减少采购或进行调拨。',
                    department=inventory.location.department,
                    responsible_person=inventory.location.manager,
                    reference_type='InventoryRecord',
                    reference_id=inventory.id,
                )
    
    @staticmethod
    def check_issue_due_alerts():
        """
        检查领用到期预警
        """
        from workflows.models import IssueOrder, IssueOrderItem
        
        today = timezone.now().date()
        due_soon = today + timezone.timedelta(days=3)
        
        due_items = IssueOrderItem.objects.select_related(
            'issue_order', 'material', 'issue_order__recipient', 'issue_order__department'
        ).filter(
            issue_order__status='ISSUED',
            expected_return_date__lte=due_soon,
            expected_return_date__gte=today,
            return_quantity__lt=F('quantity'),
        )
        
        for item in due_items:
            existing_alert = AlertRecord.objects.filter(
                type='ISSUE_DUE',
                reference_type='IssueOrderItem',
                reference_id=item.id,
                is_resolved=False,
            ).first()
            
            if not existing_alert:
                days_remaining = (item.expected_return_date - today).days
                AlertRecord.objects.create(
                    type='ISSUE_DUE',
                    severity='WARNING' if days_remaining <= 1 else 'INFO',
                    title=f'领用到期提醒：{item.material.name}',
                    message=f'物资 {item.material.name}（{item.material.code}）\n'
                            f'领用单：{item.issue_order.issue_no}\n'
                            f'领用人：{item.issue_order.recipient.get_full_name()}\n'
                            f'领用数量：{item.quantity}\n'
                            f'已归还数量：{item.return_quantity}\n'
                            f'预计归还日期：{item.expected_return_date}\n'
                            f'剩余天数：{days_remaining}天',
                    department=item.issue_order.department,
                    responsible_person=item.issue_order.recipient,
                    reference_type='IssueOrderItem',
                    reference_id=item.id,
                    reference_no=item.issue_order.issue_no,
                )
                
                Message.objects.create(
                    type='ALERT',
                    channel='IN_APP',
                    recipient=item.issue_order.recipient,
                    subject=f'领用到期提醒：{item.material.name}',
                    content=f'您领用的物资 {item.material.name}（{item.material.code}）即将到期。\n'
                            f'预计归还日期：{item.expected_return_date}\n'
                            f'剩余天数：{days_remaining}天\n'
                            f'请及时归还物资。',
                    priority='HIGH' if days_remaining <= 1 else 'MEDIUM',
                    is_popup=True,
                    reference_type='IssueOrderItem',
                    reference_id=item.id,
                    reference_no=item.issue_order.issue_no,
                )
