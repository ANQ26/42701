from django.db import transaction
from django.utils import timezone
from django.template import Template, Context
from django.conf import settings
from .models import (
    MessageTemplate, Message, TodoItem,
    NotificationConfig, AlertRecord,
)
from users.models import CustomUser
from departments.models import Department
import json


class MessageService:
    """
    消息服务类
    """
    
    @staticmethod
    def get_template(message_type, channel='IN_APP'):
        """
        获取消息模板
        """
        try:
            template = MessageTemplate.objects.filter(
                type=message_type,
                channel=channel,
                is_active=True,
                is_default=True
            ).first()
            
            if not template:
                template = MessageTemplate.objects.filter(
                    type=message_type,
                    channel=channel,
                    is_active=True
                ).first()
            
            return template
        except MessageTemplate.DoesNotExist:
            return None
    
    @staticmethod
    def render_template(template, variables):
        """
        渲染模板内容
        """
        if not template:
            return '', ''
        
        try:
            subject_template = Template(template.subject)
            content_template = Template(template.content)
            
            context = Context(variables)
            
            subject = subject_template.render(context)
            content = content_template.render(context)
            
            return subject, content
        except Exception as e:
            return template.subject, template.content
    
    @staticmethod
    @transaction.atomic
    def send_message(recipient, message_type, variables=None, 
                     sender=None, department=None, channel='IN_APP',
                     priority='MEDIUM', is_popup=False,
                     reference_type=None, reference_id=None, reference_no=None,
                     action_url=None, action_label=None,
                     scheduled_send_time=None):
        """
        发送消息
        """
        if variables is None:
            variables = {}
        
        template = MessageService.get_template(message_type, channel)
        
        if template:
            subject, content = MessageService.render_template(template, variables)
        else:
            subject = variables.get('subject', '系统消息')
            content = variables.get('content', '')
        
        message = Message.objects.create(
            template=template,
            type=message_type,
            channel=channel,
            sender=sender,
            recipient=recipient,
            department=department,
            subject=subject,
            content=content,
            summary=content[:500] if len(content) > 500 else content,
            priority=priority,
            status='PENDING',
            is_read=False,
            is_popup=is_popup,
            popup_displayed=False,
            reference_type=reference_type,
            reference_id=reference_id,
            reference_no=reference_no,
            action_url=action_url,
            action_label=action_label,
            scheduled_send_time=scheduled_send_time,
        )
        
        if not scheduled_send_time:
            message.status = 'SENT'
            message.sent_at = timezone.now()
            message.save()
            
            MessageService._notify_user(message)
        
        return message
    
    @staticmethod
    def _notify_user(message):
        """
        通知用户（实际发送通知）
        """
        pass
    
    @staticmethod
    @transaction.atomic
    def send_broadcast(message_type, recipients, variables=None,
                        sender=None, department=None, channel='IN_APP',
                        priority='MEDIUM', is_popup=False):
        """
        发送广播消息
        """
        if variables is None:
            variables = {}
        
        messages = []
        for recipient in recipients:
            message = MessageService.send_message(
                recipient=recipient,
                message_type=message_type,
                variables=variables,
                sender=sender,
                department=department,
                channel=channel,
                priority=priority,
                is_popup=is_popup,
            )
            messages.append(message)
        
        return messages
    
    @staticmethod
    @transaction.atomic
    def mark_as_read(message, user):
        """
        标记消息为已读
        """
        if message.recipient != user:
            raise PermissionDenied("您没有权限操作此消息")
        
        if message.is_read:
            return message
        
        message.is_read = True
        message.read_at = timezone.now()
        message.save()
        
        return message
    
    @staticmethod
    def get_unread_count(user):
        """
        获取用户未读消息数量
        """
        return Message.objects.filter(
            recipient=user,
            is_read=False,
            status='SENT'
        ).count()
    
    @staticmethod
    def get_pending_popup_messages(user):
        """
        获取待弹窗显示的消息
        """
        return Message.objects.filter(
            recipient=user,
            is_popup=True,
            popup_displayed=False,
            status='SENT'
        ).order_by('-priority', '-created_at')
    
    @staticmethod
    @transaction.atomic
    def mark_popup_as_displayed(message, user):
        """
        标记弹窗为已显示
        """
        if message.recipient != user:
            raise PermissionDenied("您没有权限操作此消息")
        
        message.popup_displayed = True
        message.save()
        
        return message


class TodoService:
    """
    待办事项服务类
    """
    
    @staticmethod
    @transaction.atomic
    def create_todo(todo_type, title, assignee, description='',
                    assignor=None, department=None, priority='MEDIUM',
                    due_date=None, reminder_days=1,
                    reference_type=None, reference_id=None, reference_no=None,
                    action_url=None, action_label=None, parent_todo=None):
        """
        创建待办事项
        """
        todo = TodoItem.objects.create(
            type=todo_type,
            title=title,
            description=description,
            assignee=assignee,
            assignor=assignor,
            department=department,
            priority=priority,
            status='PENDING',
            due_date=due_date,
            reminder_days=reminder_days,
            reminder_sent=False,
            progress=0,
            parent_todo=parent_todo,
            reference_type=reference_type,
            reference_id=reference_id,
            reference_no=reference_no,
            action_url=action_url,
            action_label=action_label,
        )
        
        if due_date:
            MessageService.send_message(
                recipient=assignee,
                message_type='TASK_ASSIGNED',
                variables={
                    'title': title,
                    'description': description,
                    'due_date': due_date.strftime('%Y-%m-%d'),
                    'priority': priority,
                },
                department=department,
                priority='HIGH' if priority in ['HIGH', 'URGENT'] else 'MEDIUM',
                is_popup=True,
                reference_type='TodoItem',
                reference_id=todo.id,
                reference_no=todo.todo_no,
            )
        
        return todo
    
    @staticmethod
    @transaction.atomic
    def assign_todo(todo, assignee, assignor):
        """
        分配待办事项
        """
        if todo.status != 'PENDING':
            raise ValidationError("只能分配待处理状态的待办事项")
        
        todo.assignee = assignee
        todo.assignor = assignor
        todo.status = 'ASSIGNED'
        todo.save()
        
        MessageService.send_message(
            recipient=assignee,
            message_type='TASK_ASSIGNED',
            variables={
                'title': todo.title,
                'description': todo.description,
                'due_date': todo.due_date.strftime('%Y-%m-%d') if todo.due_date else '',
                'priority': todo.priority,
            },
            sender=assignor,
            department=todo.department,
            priority='HIGH' if todo.priority in ['HIGH', 'URGENT'] else 'MEDIUM',
            is_popup=True,
            reference_type='TodoItem',
            reference_id=todo.id,
            reference_no=todo.todo_no,
        )
        
        return todo
    
    @staticmethod
    @transaction.atomic
    def start_todo(todo, user):
        """
        开始待办事项
        """
        if todo.assignee != user:
            raise PermissionDenied("您没有权限操作此待办事项")
        
        if todo.status not in ['PENDING', 'ASSIGNED']:
            raise ValidationError("只能开始待处理或已分配状态的待办事项")
        
        todo.status = 'IN_PROGRESS'
        todo.progress = 10
        todo.save()
        
        return todo
    
    @staticmethod
    @transaction.atomic
    def update_progress(todo, progress, user):
        """
        更新进度
        """
        if todo.assignee != user:
            raise PermissionDenied("您没有权限操作此待办事项")
        
        if todo.status == 'COMPLETED':
            raise ValidationError("已完成的待办事项无法更新进度")
        
        if progress < 0 or progress > 100:
            raise ValidationError("进度值必须在0-100之间")
        
        todo.progress = progress
        
        if progress == 100:
            todo.status = 'COMPLETED'
            todo.completed_by = user
            todo.completed_at = timezone.now()
        
        todo.save()
        
        return todo
    
    @staticmethod
    @transaction.atomic
    def complete_todo(todo, result, user):
        """
        完成待办事项
        """
        if todo.assignee != user:
            raise PermissionDenied("您没有权限操作此待办事项")
        
        if todo.status == 'COMPLETED':
            return todo
        
        todo.status = 'COMPLETED'
        todo.progress = 100
        todo.result = result
        todo.completed_by = user
        todo.completed_at = timezone.now()
        todo.save()
        
        if todo.assignor and todo.assignor != user:
            MessageService.send_message(
                recipient=todo.assignor,
                message_type='TASK_ASSIGNED',
                variables={
                    'title': todo.title,
                    'result': result,
                    'completed_by': user.get_full_name(),
                    'completed_at': timezone.now().strftime('%Y-%m-%d %H:%M:%S'),
                },
                department=todo.department,
                priority='MEDIUM',
                reference_type='TodoItem',
                reference_id=todo.id,
                reference_no=todo.todo_no,
            )
        
        return todo
    
    @staticmethod
    def get_pending_todos(user):
        """
        获取用户待处理的待办事项
        """
        return TodoItem.objects.filter(
            assignee=user,
            status__in=['PENDING', 'ASSIGNED', 'IN_PROGRESS']
        ).order_by('-priority', 'due_date', '-created_at')
    
    @staticmethod
    def get_overdue_todos():
        """
        获取逾期的待办事项
        """
        today = timezone.now().date()
        return TodoItem.objects.filter(
            status__in=['PENDING', 'ASSIGNED', 'IN_PROGRESS'],
            due_date__lt=today,
        )
    
    @staticmethod
    @transaction.atomic
    def check_reminders():
        """
        检查待办事项提醒
        """
        today = timezone.now().date()
        reminder_date = today + timezone.timedelta(days=1)
        
        due_soon_todos = TodoItem.objects.filter(
            status__in=['PENDING', 'ASSIGNED', 'IN_PROGRESS'],
            due_date=reminder_date,
            reminder_sent=False,
        )
        
        for todo in due_soon_todos:
            MessageService.send_message(
                recipient=todo.assignee,
                message_type='TASK_DUE',
                variables={
                    'title': todo.title,
                    'due_date': todo.due_date.strftime('%Y-%m-%d'),
                    'priority': todo.priority,
                },
                department=todo.department,
                priority='HIGH' if todo.priority in ['HIGH', 'URGENT'] else 'MEDIUM',
                is_popup=True,
                reference_type='TodoItem',
                reference_id=todo.id,
                reference_no=todo.todo_no,
            )
            
            todo.reminder_sent = True
            todo.save()
        
        overdue_todos = TodoItem.objects.filter(
            status__in=['PENDING', 'ASSIGNED', 'IN_PROGRESS'],
            due_date__lt=today,
        )
        
        for todo in overdue_todos:
            if not todo.reminder_sent or (timezone.now() - todo.updated_at).days >= 1:
                AlertRecord.objects.create(
                    type='TASK_OVERDUE',
                    severity='WARNING' if todo.priority == 'MEDIUM' else 'DANGER',
                    title=f'任务逾期提醒：{todo.title}',
                    message=f'任务 {todo.todo_no} 已逾期。\n'
                            f'任务标题：{todo.title}\n'
                            f'截止日期：{todo.due_date}\n'
                            f'优先级：{todo.get_priority_display()}\n'
                            f'请尽快处理。',
                    department=todo.department,
                    responsible_person=todo.assignee,
                    reference_type='TodoItem',
                    reference_id=todo.id,
                    reference_no=todo.todo_no,
                )
                
                MessageService.send_message(
                    recipient=todo.assignee,
                    message_type='TASK_DUE',
                    variables={
                        'title': todo.title,
                        'due_date': todo.due_date.strftime('%Y-%m-%d'),
                        'priority': todo.priority,
                        'is_overdue': 'true',
                    },
                    department=todo.department,
                    priority='URGENT',
                    is_popup=True,
                    reference_type='TodoItem',
                    reference_id=todo.id,
                    reference_no=todo.todo_no,
                )


class NotificationConfigService:
    """
    通知配置服务类
    """
    
    @staticmethod
    def get_user_config(user, notification_type):
        """
        获取用户通知配置
        """
        try:
            return NotificationConfig.objects.get(user=user, notification_type=notification_type)
        except NotificationConfig.DoesNotExist:
            return None
    
    @staticmethod
    @transaction.atomic
    def set_user_config(user, notification_type, is_enabled=True, channels='IN_APP',
                         is_popup=True, popup_priority='MEDIUM', reminder_days=1,
                         sound_enabled=True, vibration_enabled=True):
        """
        设置用户通知配置
        """
        config, created = NotificationConfig.objects.get_or_create(
            user=user,
            notification_type=notification_type,
            defaults={
                'is_enabled': is_enabled,
                'channels': channels,
                'is_popup': is_popup,
                'popup_priority': popup_priority,
                'reminder_days': reminder_days,
                'reminder_times': '09:00',
                'sound_enabled': sound_enabled,
                'vibration_enabled': vibration_enabled,
            }
        )
        
        if not created:
            config.is_enabled = is_enabled
            config.channels = channels
            config.is_popup = is_popup
            config.popup_priority = popup_priority
            config.reminder_days = reminder_days
            config.sound_enabled = sound_enabled
            config.vibration_enabled = vibration_enabled
            config.save()
        
        return config
    
    @staticmethod
    def should_notify(user, notification_type, priority='MEDIUM'):
        """
        检查是否应该通知用户
        """
        config = NotificationConfigService.get_user_config(user, notification_type)
        
        if config is None:
            return True
        
        if not config.is_enabled:
            return False
        
        return True
    
    @staticmethod
    def should_show_popup(user, notification_type, priority='MEDIUM'):
        """
        检查是否应该弹窗显示
        """
        config = NotificationConfigService.get_user_config(user, notification_type)
        
        if config is None:
            return True
        
        if not config.is_popup:
            return False
        
        priority_order = ['LOW', 'MEDIUM', 'HIGH', 'URGENT']
        config_priority_index = priority_order.index(config.popup_priority)
        current_priority_index = priority_order.index(priority)
        
        return current_priority_index >= config_priority_index


class AlertService:
    """
    预警服务类
    """
    
    @staticmethod
    @transaction.atomic
    def create_alert(alert_type, severity, title, message, detail='',
                     department=None, responsible_person=None,
                     reference_type=None, reference_id=None, reference_no=None,
                     action_url=None):
        """
        创建预警记录
        """
        alert = AlertRecord.objects.create(
            type=alert_type,
            severity=severity,
            title=title,
            message=message,
            detail=detail,
            department=department,
            responsible_person=responsible_person,
            reference_type=reference_type,
            reference_id=reference_id,
            reference_no=reference_no,
            action_url=action_url,
            is_resolved=False,
        )
        
        if responsible_person:
            priority_map = {
                'INFO': 'LOW',
                'WARNING': 'MEDIUM',
                'DANGER': 'HIGH',
                'CRITICAL': 'URGENT',
            }
            
            MessageService.send_message(
                recipient=responsible_person,
                message_type='ALERT',
                variables={
                    'title': title,
                    'message': message,
                    'severity': severity,
                    'alert_type': alert_type,
                },
                department=department,
                priority=priority_map.get(severity, 'MEDIUM'),
                is_popup=severity in ['DANGER', 'CRITICAL'],
                reference_type='AlertRecord',
                reference_id=alert.id,
            )
            
            TodoService.create_todo(
                todo_type='OTHER',
                title=f'处理预警：{title}',
                assignee=responsible_person,
                description=message,
                department=department,
                priority=priority_map.get(severity, 'MEDIUM'),
                reference_type='AlertRecord',
                reference_id=alert.id,
                reference_no=alert.alert_no,
                action_url=action_url,
            )
        
        return alert
    
    @staticmethod
    @transaction.atomic
    def resolve_alert(alert, resolved_by, resolution=''):
        """
        处理预警
        """
        if alert.is_resolved:
            return alert
        
        alert.is_resolved = True
        alert.resolved_by = resolved_by
        alert.resolved_at = timezone.now()
        alert.resolution = resolution
        alert.save()
        
        pending_todos = TodoItem.objects.filter(
            reference_type='AlertRecord',
            reference_id=alert.id,
            status__in=['PENDING', 'ASSIGNED', 'IN_PROGRESS'],
        )
        
        for todo in pending_todos:
            TodoService.complete_todo(todo, resolution, resolved_by)
        
        return alert
    
    @staticmethod
    def get_active_alerts(department=None, responsible_person=None, alert_type=None):
        """
        获取活跃的预警
        """
        query = AlertRecord.objects.filter(is_resolved=False)
        
        if department:
            query = query.filter(department=department)
        
        if responsible_person:
            query = query.filter(responsible_person=responsible_person)
        
        if alert_type:
            query = query.filter(type=alert_type)
        
        return query.order_by('-severity', '-created_at')


class SystemNotificationService:
    """
    系统通知服务类
    """
    
    @staticmethod
    def check_all_alerts():
        """
        检查所有预警
        """
        from inventory.services import InventoryAlertService
        from maintenance.services import MaintenanceAlertService
        
        InventoryAlertService.check_low_stock_alerts()
        InventoryAlertService.check_high_stock_alerts()
        InventoryAlertService.check_issue_due_alerts()
        
        MaintenanceAlertService.check_maintenance_due_alerts()
        MaintenanceAlertService.check_replacement_due_alerts()
        
        TodoService.check_reminders()
    
    @staticmethod
    def send_daily_report():
        """
        发送日报
        """
        pass
    
    @staticmethod
    def send_weekly_report():
        """
        发送周报
        """
        pass
    
    @staticmethod
    def send_monthly_report():
        """
        发送月报
        """
        pass
