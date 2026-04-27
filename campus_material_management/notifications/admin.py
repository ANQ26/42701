from django.contrib import admin
from .models import (
    MessageTemplate, Message, TodoItem,
    NotificationConfig, AlertRecord,
)


class MessageTemplateAdmin(admin.ModelAdmin):
    """
    消息模板管理界面
    """
    list_display = ('name', 'type', 'channel', 'subject', 'is_active', 'is_default')
    list_filter = ('type', 'channel', 'is_active', 'is_default')
    search_fields = ('name', 'subject', 'content', 'variables')
    ordering = ('type', 'channel', '-is_default')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('name', 'type', 'channel', 'is_active', 'is_default')}),
        ('模板内容', {'fields': ('subject', 'content', 'variables')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class MessageAdmin(admin.ModelAdmin):
    """
    消息管理界面
    """
    list_display = ('message_no', 'type', 'channel', 'sender', 'recipient', 'subject', 
                    'priority', 'status', 'is_read', 'is_popup', 'created_at')
    list_filter = ('type', 'channel', 'priority', 'status', 'is_read', 'is_popup', 'created_at')
    search_fields = ('message_no', 'subject', 'content', 'summary', 'recipient__username', 'sender__username')
    ordering = ('-created_at', '-priority')
    readonly_fields = ('created_at', 'updated_at', 'sent_at', 'read_at')
    
    fieldsets = (
        (None, {'fields': ('message_no', 'template', 'type', 'channel')}),
        ('发送信息', {'fields': ('sender', 'recipient', 'department')}),
        ('消息内容', {'fields': ('subject', 'content', 'summary')}),
        ('状态与优先级', {'fields': ('priority', 'status', 'is_read', 'read_at', 'is_popup', 'popup_displayed')}),
        ('关联信息', {'fields': ('reference_type', 'reference_id', 'reference_no', 'action_url', 'action_label')}),
        ('发送信息', {'fields': ('scheduled_send_time', 'sent_at', 'error_message')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class TodoItemAdmin(admin.ModelAdmin):
    """
    待办事项管理界面
    """
    list_display = ('todo_no', 'type', 'title', 'assignee', 'assignor', 'priority', 
                    'status', 'due_date', 'progress', 'created_at')
    list_filter = ('type', 'priority', 'status', 'due_date', 'created_at')
    search_fields = ('todo_no', 'title', 'description', 'result', 'assignee__username')
    ordering = ('-priority', 'due_date', '-created_at')
    readonly_fields = ('created_at', 'updated_at', 'completed_at')
    
    fieldsets = (
        (None, {'fields': ('todo_no', 'type', 'title', 'description')}),
        ('分配信息', {'fields': ('assignee', 'assignor', 'department', 'parent_todo')}),
        ('状态信息', {'fields': ('priority', 'status', 'progress', 'result', 'completed_by', 'completed_at')}),
        ('时间信息', {'fields': ('due_date', 'reminder_days', 'reminder_sent')}),
        ('关联信息', {'fields': ('reference_type', 'reference_id', 'reference_no', 'action_url', 'action_label')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class NotificationConfigAdmin(admin.ModelAdmin):
    """
    通知配置管理界面
    """
    list_display = ('user', 'notification_type', 'is_enabled', 'channels', 
                    'is_popup', 'popup_priority', 'reminder_days')
    list_filter = ('notification_type', 'is_enabled', 'is_popup', 'popup_priority')
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
    ordering = ('user', 'notification_type')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        (None, {'fields': ('user', 'notification_type', 'is_enabled')}),
        ('渠道配置', {'fields': ('channels',)}),
        ('弹窗配置', {'fields': ('is_popup', 'popup_priority')}),
        ('提醒配置', {'fields': ('reminder_days', 'reminder_times')}),
        ('其他配置', {'fields': ('sound_enabled', 'vibration_enabled')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


class AlertRecordAdmin(admin.ModelAdmin):
    """
    预警记录管理界面
    """
    list_display = ('alert_no', 'type', 'severity', 'title', 'department', 
                    'responsible_person', 'is_resolved', 'created_at')
    list_filter = ('type', 'severity', 'is_resolved', 'department', 'created_at')
    search_fields = ('alert_no', 'title', 'message', 'detail', 'resolution')
    ordering = ('-created_at', '-severity')
    readonly_fields = ('created_at', 'updated_at', 'resolved_at')
    
    fieldsets = (
        (None, {'fields': ('alert_no', 'type', 'severity')}),
        ('预警内容', {'fields': ('title', 'message', 'detail')}),
        ('关联信息', {'fields': ('department', 'responsible_person', 
                                   'reference_type', 'reference_id', 'reference_no', 'action_url')}),
        ('处理信息', {'fields': ('is_resolved', 'resolved_by', 'resolved_at', 'resolution')}),
        ('时间戳', {'fields': ('created_at', 'updated_at')}),
    )


admin.site.register(MessageTemplate, MessageTemplateAdmin)
admin.site.register(Message, MessageAdmin)
admin.site.register(TodoItem, TodoItemAdmin)
admin.site.register(NotificationConfig, NotificationConfigAdmin)
admin.site.register(AlertRecord, AlertRecordAdmin)
