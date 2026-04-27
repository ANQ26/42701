from django.db import transaction
from django.utils import timezone
from django.db.models import F, Sum
from datetime import timedelta
from .models import (
    MaintenancePlan, MaintenanceTask,
    ReplacementPlan, ReplacementTask,
    MaterialUsageRecord,
)
from materials.models import Material, MaterialCategory
from inventory.models import InventoryRecord
from departments.models import Department
from notifications.models import Message, TodoItem, AlertRecord


class MaintenanceService:
    """
    维保服务类
    """
    
    @staticmethod
    @transaction.atomic
    def create_maintenance_plan(name, maintenance_type, cycle_value, cycle_unit, 
                                 start_date, created_by, category=None, material=None,
                                 department=None, location=None, description='',
                                 warning_days=7, estimated_duration=0, estimated_cost=0,
                                 required_skills='', responsible_person=None):
        """
        创建维保计划
        """
        plan = MaintenancePlan.objects.create(
            name=name,
            type=maintenance_type,
            category=category,
            material=material,
            department=department,
            location=location,
            description=description,
            cycle_value=cycle_value,
            cycle_unit=cycle_unit,
            warning_days=warning_days,
            required_skills=required_skills,
            estimated_duration=estimated_duration,
            estimated_cost=estimated_cost,
            start_date=start_date,
            status='DRAFT',
            created_by=created_by,
            responsible_person=responsible_person,
        )
        
        return plan
    
    @staticmethod
    @transaction.atomic
    def activate_maintenance_plan(plan):
        """
        激活维保计划
        """
        if plan.status != 'DRAFT':
            raise ValidationError("只能激活草稿状态的维保计划")
        
        plan.status = 'ACTIVE'
        plan.save()
        
        MaintenanceService._generate_initial_tasks(plan)
        
        return plan
    
    @staticmethod
    def _generate_initial_tasks(plan):
        """
        生成初始维保任务
        """
        materials = MaintenanceService._get_plan_materials(plan)
        
        for material in materials:
            locations = MaintenanceService._get_material_locations(material, plan)
            
            for location in locations:
                next_maintenance_date = MaintenanceService._calculate_next_date(
                    plan.start_date, plan.cycle_value, plan.cycle_unit
                )
                
                MaintenanceTask.objects.create(
                    plan=plan,
                    title=f'{plan.name} - {material.name}',
                    description=plan.description,
                    material=material,
                    location=location,
                    planned_date=next_maintenance_date,
                    deadline_date=next_maintenance_date + timedelta(days=plan.warning_days),
                    priority='MEDIUM',
                    status='PENDING',
                    estimated_duration=plan.estimated_duration,
                    actual_duration=0,
                    actual_cost=0,
                    assigned_to=plan.responsible_person,
                )
    
    @staticmethod
    def _get_plan_materials(plan):
        """
        获取计划适用的物资
        """
        if plan.material:
            return [plan.material]
        
        if plan.category:
            return list(Material.objects.filter(category=plan.category, status='ACTIVE'))
        
        return list(Material.objects.filter(status='ACTIVE'))
    
    @staticmethod
    def _get_material_locations(material, plan):
        """
        获取物资的存放位置
        """
        query = InventoryRecord.objects.filter(material=material, quantity__gt=0)
        
        if plan.location:
            query = query.filter(location=plan.location)
        
        if plan.department:
            query = query.filter(location__department=plan.department)
        
        return [record.location for record in query.select_related('location')]
    
    @staticmethod
    def _calculate_next_date(current_date, cycle_value, cycle_unit):
        """
        计算下一次日期
        """
        if cycle_unit == 'DAYS':
            return current_date + timedelta(days=cycle_value)
        elif cycle_unit == 'WEEKS':
            return current_date + timedelta(weeks=cycle_value)
        elif cycle_unit == 'MONTHS':
            months = cycle_value
            year = current_date.year + (current_date.month + months - 1) // 12
            month = (current_date.month + months - 1) % 12 + 1
            day = min(current_date.day, [31,29 if year%4==0 and (year%100!=0 or year%400==0) else 28,31,30,31,30,31,31,30,31,30,31][month-1])
            return current_date.replace(year=year, month=month, day=day)
        elif cycle_unit == 'YEARS':
            year = current_date.year + cycle_value
            month = current_date.month
            day = min(current_date.day, [31,29 if year%4==0 and (year%100!=0 or year%400==0) else 28,31,30,31,30,31,31,30,31,30,31][month-1])
            return current_date.replace(year=year, month=month, day=day)
        
        return current_date
    
    @staticmethod
    @transaction.atomic
    def assign_maintenance_task(task, assignee, assignor):
        """
        分配维保任务
        """
        if task.status != 'PENDING':
            raise ValidationError("只能分配待处理状态的任务")
        
        task.assigned_to = assignee
        task.status = 'ASSIGNED'
        task.save()
        
        TodoItem.objects.create(
            type='MAINTENANCE',
            title=f'维保任务：{task.title}',
            description=f'您有一个新的维保任务：\n任务名称：{task.title}\n计划日期：{task.planned_date}\n截止日期：{task.deadline_date}\n物资：{task.material.name}\n位置：{task.location.name}',
            assignee=assignee,
            priority=task.priority,
            status='PENDING',
            due_date=task.deadline_date,
            reference_type='MaintenanceTask',
            reference_id=task.id,
            reference_no=task.task_no,
        )
        
        Message.objects.create(
            type='TASK',
            channel='IN_APP',
            recipient=assignee,
            subject='新的维保任务分配',
            content=f'您有一个新的维保任务：\n任务编号：{task.task_no}\n任务名称：{task.title}\n计划日期：{task.planned_date}\n截止日期：{task.deadline_date}\n物资：{task.material.name}\n位置：{task.location.name}',
            priority='HIGH' if task.priority in ['HIGH', 'URGENT'] else 'MEDIUM',
            is_popup=True,
            reference_type='MaintenanceTask',
            reference_id=task.id,
            reference_no=task.task_no,
        )
        
        return task
    
    @staticmethod
    @transaction.atomic
    def start_maintenance_task(task, operator):
        """
        开始维保任务
        """
        if task.status != 'ASSIGNED':
            raise ValidationError("只能开始已分配状态的任务")
        
        task.status = 'IN_PROGRESS'
        task.save()
        
        return task
    
    @staticmethod
    @transaction.atomic
    def complete_maintenance_task(task, result, issues_found='', next_maintenance_date=None,
                                    actual_duration=0, actual_cost=0, completed_by=None):
        """
        完成维保任务
        """
        if task.status != 'IN_PROGRESS':
            raise ValidationError("只能完成进行中状态的任务")
        
        task.result = result
        task.issues_found = issues_found
        task.actual_duration = actual_duration
        task.actual_cost = actual_cost
        task.status = 'COMPLETED'
        task.completed_by = completed_by
        task.actual_date = timezone.now().date()
        
        if next_maintenance_date:
            task.next_maintenance_date = next_maintenance_date
        elif task.plan:
            task.next_maintenance_date = MaintenanceService._calculate_next_date(
                timezone.now().date(), task.plan.cycle_value, task.plan.cycle_unit
            )
        
        task.save()
        
        todo_item = TodoItem.objects.filter(
            reference_type='MaintenanceTask',
            reference_id=task.id,
            status='PENDING',
        ).first()
        if todo_item:
            todo_item.status = 'COMPLETED'
            todo_item.progress = 100
            todo_item.completed_by = completed_by
            todo_item.completed_at = timezone.now()
            todo_item.result = result
            todo_item.save()
        
        if task.plan and task.next_maintenance_date:
            MaintenanceTask.objects.create(
                plan=task.plan,
                title=f'{task.plan.name} - {task.material.name}',
                description=task.plan.description,
                material=task.material,
                location=task.location,
                planned_date=task.next_maintenance_date,
                deadline_date=task.next_maintenance_date + timedelta(days=task.plan.warning_days),
                priority='MEDIUM',
                status='PENDING',
                estimated_duration=task.plan.estimated_duration,
                actual_duration=0,
                actual_cost=0,
                assigned_to=task.plan.responsible_person,
            )
        
        return task


class ReplacementService:
    """
    定期更换服务类
    """
    
    @staticmethod
    @transaction.atomic
    def create_replacement_plan(name, cycle_value, cycle_unit, start_date, created_by,
                                 category=None, material=None, replacement_material=None,
                                 description='', warning_days=15, estimated_cost=0,
                                 responsible_person=None):
        """
        创建更换计划
        """
        plan = ReplacementPlan.objects.create(
            name=name,
            category=category,
            material=material,
            description=description,
            cycle_value=cycle_value,
            cycle_unit=cycle_unit,
            warning_days=warning_days,
            replacement_material=replacement_material,
            estimated_cost=estimated_cost,
            start_date=start_date,
            status='DRAFT',
            created_by=created_by,
            responsible_person=responsible_person,
        )
        
        return plan
    
    @staticmethod
    @transaction.atomic
    def activate_replacement_plan(plan):
        """
        激活更换计划
        """
        if plan.status != 'DRAFT':
            raise ValidationError("只能激活草稿状态的更换计划")
        
        plan.status = 'ACTIVE'
        plan.save()
        
        ReplacementService._generate_initial_tasks(plan)
        
        return plan
    
    @staticmethod
    def _generate_initial_tasks(plan):
        """
        生成初始更换任务
        """
        materials = MaintenanceService._get_plan_materials(plan)
        
        for material in materials:
            inventory_records = InventoryRecord.objects.filter(
                material=material, quantity__gt=0
            ).select_related('location')
            
            for inventory in inventory_records:
                next_replacement_date = MaintenanceService._calculate_next_date(
                    plan.start_date, plan.cycle_value, plan.cycle_unit
                )
                
                ReplacementTask.objects.create(
                    plan=plan,
                    title=f'{plan.name} - {material.name}',
                    description=plan.description,
                    old_material=material,
                    old_location=inventory.location,
                    old_quantity=inventory.quantity,
                    new_material=plan.replacement_material or material,
                    new_location=inventory.location,
                    new_quantity=inventory.quantity,
                    planned_date=next_replacement_date,
                    deadline_date=next_replacement_date + timedelta(days=plan.warning_days),
                    priority='MEDIUM',
                    status='PENDING',
                    estimated_cost=plan.estimated_cost,
                    actual_cost=0,
                    assigned_to=plan.responsible_person,
                )
    
    @staticmethod
    @transaction.atomic
    def assign_replacement_task(task, assignee, assignor):
        """
        分配更换任务
        """
        if task.status != 'PENDING':
            raise ValidationError("只能分配待处理状态的任务")
        
        task.assigned_to = assignee
        task.status = 'ASSIGNED'
        task.save()
        
        TodoItem.objects.create(
            type='REPLACEMENT',
            title=f'更换任务：{task.title}',
            description=f'您有一个新的更换任务：\n任务名称：{task.title}\n计划日期：{task.planned_date}\n截止日期：{task.deadline_date}\n旧物资：{task.old_material.name}\n新物资：{task.new_material.name}',
            assignee=assignee,
            priority=task.priority,
            status='PENDING',
            due_date=task.deadline_date,
            reference_type='ReplacementTask',
            reference_id=task.id,
            reference_no=task.task_no,
        )
        
        Message.objects.create(
            type='TASK',
            channel='IN_APP',
            recipient=assignee,
            subject='新的更换任务分配',
            content=f'您有一个新的更换任务：\n任务编号：{task.task_no}\n任务名称：{task.title}\n计划日期：{task.planned_date}\n截止日期：{task.deadline_date}\n旧物资：{task.old_material.name}\n新物资：{task.new_material.name}',
            priority='HIGH' if task.priority in ['HIGH', 'URGENT'] else 'MEDIUM',
            is_popup=True,
            reference_type='ReplacementTask',
            reference_id=task.id,
            reference_no=task.task_no,
        )
        
        return task
    
    @staticmethod
    @transaction.atomic
    def complete_replacement_task(task, old_material_disposal, result='',
                                    next_replacement_date=None, actual_cost=0,
                                    completed_by=None):
        """
        完成更换任务
        """
        if task.status != 'ASSIGNED':
            raise ValidationError("只能完成已分配状态的任务")
        
        task.old_material_disposal = old_material_disposal
        task.result = result
        task.actual_cost = actual_cost
        task.status = 'COMPLETED'
        task.completed_by = completed_by
        task.actual_date = timezone.now().date()
        
        if next_replacement_date:
            task.next_replacement_date = next_replacement_date
        elif task.plan:
            task.next_replacement_date = MaintenanceService._calculate_next_date(
                timezone.now().date(), task.plan.cycle_value, task.plan.cycle_unit
            )
        
        task.save()
        
        todo_item = TodoItem.objects.filter(
            reference_type='ReplacementTask',
            reference_id=task.id,
            status='PENDING',
        ).first()
        if todo_item:
            todo_item.status = 'COMPLETED'
            todo_item.progress = 100
            todo_item.completed_by = completed_by
            todo_item.completed_at = timezone.now()
            todo_item.result = result
            todo_item.save()
        
        if task.plan and task.next_replacement_date:
            ReplacementTask.objects.create(
                plan=task.plan,
                title=f'{task.plan.name} - {task.old_material.name}',
                description=task.plan.description,
                old_material=task.new_material,
                old_location=task.new_location,
                old_quantity=task.new_quantity,
                new_material=task.plan.replacement_material or task.new_material,
                new_location=task.new_location,
                new_quantity=task.new_quantity,
                planned_date=task.next_replacement_date,
                deadline_date=task.next_replacement_date + timedelta(days=task.plan.warning_days),
                priority='MEDIUM',
                status='PENDING',
                estimated_cost=task.plan.estimated_cost,
                actual_cost=0,
                assigned_to=task.plan.responsible_person,
            )
        
        return task


class MaterialUsageService:
    """
    物资使用记录服务类
    """
    
    @staticmethod
    @transaction.atomic
    def record_usage(material, location, user, department, usage_type='NORMAL',
                     usage_count=1, usage_hours=0, start_time=None, end_time=None,
                     condition_before='GOOD', condition_after='GOOD',
                     issues_found='', remark=''):
        """
        记录物资使用
        """
        if start_time is None:
            start_time = timezone.now()
        
        usage_record = MaterialUsageRecord.objects.create(
            material=material,
            location=location,
            user=user,
            department=department,
            usage_type=usage_type,
            usage_count=usage_count,
            usage_hours=usage_hours,
            start_time=start_time,
            end_time=end_time,
            condition_before=condition_before,
            condition_after=condition_after,
            issues_found=issues_found,
            remark=remark,
        )
        
        if condition_after in ['DAMAGED', 'BROKEN'] and issues_found:
            AlertRecord.objects.create(
                type='MAINTENANCE_OVERDUE' if condition_after == 'BROKEN' else 'INVENTORY_LOW',
                severity='DANGER' if condition_after == 'BROKEN' else 'WARNING',
                title=f'物资损坏提醒：{material.name}',
                message=f'物资 {material.name}（{material.code}）在使用后状态变为 {condition_after}。\n'
                        f'位置：{location.name}\n'
                        f'使用人：{user.get_full_name()}\n'
                        f'发现问题：{issues_found}',
                department=department,
                responsible_person=location.manager,
                reference_type='MaterialUsageRecord',
                reference_id=usage_record.id,
            )
        
        return usage_record
    
    @staticmethod
    @transaction.atomic
    def end_usage(usage_record, end_time=None, condition_after='GOOD',
                  issues_found='', usage_hours=None):
        """
        结束物资使用
        """
        if end_time is None:
            end_time = timezone.now()
        
        usage_record.end_time = end_time
        usage_record.condition_after = condition_after
        usage_record.issues_found = issues_found
        
        if usage_hours is not None:
            usage_record.usage_hours = usage_hours
        else:
            duration = end_time - usage_record.start_time
            usage_record.usage_hours = duration.total_seconds() / 3600
        
        usage_record.save()
        
        if condition_after in ['DAMAGED', 'BROKEN']:
            AlertRecord.objects.create(
                type='MAINTENANCE_OVERDUE',
                severity='DANGER' if condition_after == 'BROKEN' else 'WARNING',
                title=f'物资损坏提醒：{usage_record.material.name}',
                message=f'物资 {usage_record.material.name}（{usage_record.material.code}）在使用后状态变为 {condition_after}。\n'
                        f'位置：{usage_record.location.name}\n'
                        f'使用人：{usage_record.user.get_full_name()}\n'
                        f'发现问题：{issues_found}',
                department=usage_record.department,
                responsible_person=usage_record.location.manager,
                reference_type='MaterialUsageRecord',
                reference_id=usage_record.id,
            )
        
        return usage_record


class MaintenanceAlertService:
    """
    维保预警服务类
    """
    
    @staticmethod
    def check_maintenance_due_alerts():
        """
        检查维保到期预警
        """
        today = timezone.now().date()
        due_soon = today + timedelta(days=3)
        
        due_tasks = MaintenanceTask.objects.select_related(
            'plan', 'material', 'location', 'assigned_to'
        ).filter(
            status='PENDING',
            planned_date__lte=due_soon,
            planned_date__gte=today,
        )
        
        for task in due_tasks:
            existing_alert = AlertRecord.objects.filter(
                type='MAINTENANCE_DUE',
                reference_type='MaintenanceTask',
                reference_id=task.id,
                is_resolved=False,
            ).first()
            
            if not existing_alert:
                days_remaining = (task.planned_date - today).days
                AlertRecord.objects.create(
                    type='MAINTENANCE_DUE',
                    severity='WARNING' if days_remaining <= 1 else 'INFO',
                    title=f'维保到期提醒：{task.material.name}',
                    message=f'物资 {task.material.name}（{task.material.code}）\n'
                            f'任务编号：{task.task_no}\n'
                            f'任务名称：{task.title}\n'
                            f'计划日期：{task.planned_date}\n'
                            f'截止日期：{task.deadline_date}\n'
                            f'位置：{task.location.name}\n'
                            f'剩余天数：{days_remaining}天',
                    department=task.location.department,
                    responsible_person=task.assigned_to,
                    reference_type='MaintenanceTask',
                    reference_id=task.id,
                    reference_no=task.task_no,
                )
                
                if task.assigned_to:
                    Message.objects.create(
                        type='ALERT',
                        channel='IN_APP',
                        recipient=task.assigned_to,
                        subject=f'维保到期提醒：{task.material.name}',
                        content=f'您有一个维保任务即将到期：\n'
                                f'任务编号：{task.task_no}\n'
                                f'任务名称：{task.title}\n'
                                f'计划日期：{task.planned_date}\n'
                                f'剩余天数：{days_remaining}天\n'
                                f'请及时处理。',
                        priority='HIGH' if days_remaining <= 1 else 'MEDIUM',
                        is_popup=True,
                        reference_type='MaintenanceTask',
                        reference_id=task.id,
                        reference_no=task.task_no,
                    )
    
    @staticmethod
    def check_replacement_due_alerts():
        """
        检查更换到期预警
        """
        today = timezone.now().date()
        due_soon = today + timedelta(days=7)
        
        due_tasks = ReplacementTask.objects.select_related(
            'plan', 'old_material', 'new_material', 'old_location', 'assigned_to'
        ).filter(
            status='PENDING',
            planned_date__lte=due_soon,
            planned_date__gte=today,
        )
        
        for task in due_tasks:
            existing_alert = AlertRecord.objects.filter(
                type='REPLACEMENT_DUE',
                reference_type='ReplacementTask',
                reference_id=task.id,
                is_resolved=False,
            ).first()
            
            if not existing_alert:
                days_remaining = (task.planned_date - today).days
                AlertRecord.objects.create(
                    type='REPLACEMENT_DUE',
                    severity='WARNING' if days_remaining <= 3 else 'INFO',
                    title=f'更换到期提醒：{task.old_material.name}',
                    message=f'物资 {task.old_material.name}（{task.old_material.code}）\n'
                            f'任务编号：{task.task_no}\n'
                            f'任务名称：{task.title}\n'
                            f'计划日期：{task.planned_date}\n'
                            f'截止日期：{task.deadline_date}\n'
                            f'旧物资位置：{task.old_location.name}\n'
                            f'新物资：{task.new_material.name}\n'
                            f'剩余天数：{days_remaining}天',
                    department=task.old_location.department,
                    responsible_person=task.assigned_to,
                    reference_type='ReplacementTask',
                    reference_id=task.id,
                    reference_no=task.task_no,
                )
                
                if task.assigned_to:
                    Message.objects.create(
                        type='ALERT',
                        channel='IN_APP',
                        recipient=task.assigned_to,
                        subject=f'更换到期提醒：{task.old_material.name}',
                        content=f'您有一个更换任务即将到期：\n'
                                f'任务编号：{task.task_no}\n'
                                f'任务名称：{task.title}\n'
                                f'计划日期：{task.planned_date}\n'
                                f'剩余天数：{days_remaining}天\n'
                                f'旧物资：{task.old_material.name}\n'
                                f'新物资：{task.new_material.name}\n'
                                f'请及时处理。',
                        priority='HIGH' if days_remaining <= 3 else 'MEDIUM',
                        is_popup=True,
                        reference_type='ReplacementTask',
                        reference_id=task.id,
                        reference_no=task.task_no,
                    )
