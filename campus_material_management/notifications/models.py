from django.db import models
from django.conf import settings
from departments.models import Department


class MessageTemplate(models.Model):
    """
    消息模板模型
    """
    MESSAGE_TYPES = (
        ('SYSTEM', '系统消息'),
        ('ALERT', '预警消息'),
        ('APPROVAL', '审批提醒'),
        ('TASK', '任务提醒'),
        ('INVENTORY', '库存提醒'),
        ('BUDGET', '预算提醒'),
        ('MAINTENANCE', '维保提醒'),
        ('REPLACEMENT', '更换提醒'),
        ('REPORT', '报表通知'),
    )
    
    CHANNEL_CHOICES = (
        ('IN_APP', '站内消息'),
        ('EMAIL', '邮件'),
        ('SMS', '短信'),
        ('WECHAT', '微信'),
        ('PUSH', '推送通知'),
    )
    
    name = models.CharField(max_length=100, verbose_name='模板名称')
    type = models.CharField(max_length=20, choices=MESSAGE_TYPES, verbose_name='消息类型')
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default='IN_APP', verbose_name='发送渠道')
    subject = models.CharField(max_length=200, verbose_name='消息标题')
    content = models.TextField(verbose_name='消息内容（支持变量占位符）')
    variables = models.TextField(blank=True, help_text='可用变量列表，JSON格式', verbose_name='可用变量')
    is_active = models.BooleanField(default=True, verbose_name='是否启用')
    is_default = models.BooleanField(default=False, verbose_name='是否为默认模板')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '消息模板'
        verbose_name_plural = '消息模板管理'
        unique_together = ['type', 'channel', 'is_default']
        ordering = ['type', 'channel', '-is_default']
    
    def __str__(self):
        return f"{self.name} - {self.get_type_display()} - {self.get_channel_display()}"


class Message(models.Model):
    """
    消息模型
    """
    MESSAGE_TYPES = (
        ('SYSTEM', '系统消息'),
        ('ALERT', '预警消息'),
        ('APPROVAL', '审批提醒'),
        ('TASK', '任务提醒'),
        ('INVENTORY', '库存提醒'),
        ('BUDGET', '预算提醒'),
        ('MAINTENANCE', '维保提醒'),
        ('REPLACEMENT', '更换提醒'),
        ('REPORT', '报表通知'),
    )
    
    PRIORITY_CHOICES = (
        ('LOW', '低'),
        ('MEDIUM', '中'),
        ('HIGH', '高'),
        ('URGENT', '紧急'),
    )
    
    STATUS_CHOICES = (
        ('PENDING', '待发送'),
        ('SENDING', '发送中'),
        ('SENT', '已发送'),
        ('FAILED', '发送失败'),
        ('CANCELLED', '已取消'),
    )
    
    CHANNEL_CHOICES = (
        ('IN_APP', '站内消息'),
        ('EMAIL', '邮件'),
        ('SMS', '短信'),
        ('WECHAT', '微信'),
        ('PUSH', '推送通知'),
    )
    
    message_no = models.CharField(max_length=50, unique=True, verbose_name='消息编号')
    template = models.ForeignKey(MessageTemplate, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='messages', verbose_name='使用模板')
    type = models.CharField(max_length=20, choices=MESSAGE_TYPES, verbose_name='消息类型')
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default='IN_APP', verbose_name='发送渠道')
    
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='sent_messages', verbose_name='发送人')
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                    related_name='received_messages', verbose_name='接收人')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='messages', verbose_name='所属部门')
    
    subject = models.CharField(max_length=200, verbose_name='消息标题')
    content = models.TextField(verbose_name='消息内容')
    summary = models.CharField(max_length=500, blank=True, verbose_name='消息摘要')
    
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='MEDIUM', verbose_name='优先级')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING', verbose_name='状态')
    
    is_read = models.BooleanField(default=False, verbose_name='是否已读')
    read_at = models.DateTimeField(null=True, blank=True, verbose_name='阅读时间')
    
    is_popup = models.BooleanField(default=False, verbose_name='是否弹窗提示')
    popup_displayed = models.BooleanField(default=False, verbose_name='弹窗是否已显示')
    
    reference_type = models.CharField(max_length=50, blank=True, verbose_name='关联业务类型')
    reference_id = models.IntegerField(null=True, blank=True, verbose_name='关联业务ID')
    reference_no = models.CharField(max_length=50, blank=True, verbose_name='关联业务编号')
    
    action_url = models.URLField(blank=True, verbose_name='操作链接')
    action_label = models.CharField(max_length=50, blank=True, verbose_name='操作按钮文字')
    
    scheduled_send_time = models.DateTimeField(null=True, blank=True, verbose_name='定时发送时间')
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name='实际发送时间')
    error_message = models.TextField(blank=True, verbose_name='发送错误信息')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '消息'
        verbose_name_plural = '消息管理'
        ordering = ['-created_at', '-priority']
    
    def __str__(self):
        return f"{self.message_no} - {self.subject}"
    
    def save(self, *args, **kwargs):
        if not self.message_no:
            from datetime import datetime
            today = datetime.now()
            count = Message.objects.filter(created_at__year=today.year, 
                                            created_at__month=today.month).count() + 1
            self.message_no = f"MSG{today.strftime('%Y%m%d')}{count:04d}"
        super().save(*args, **kwargs)


class TodoItem(models.Model):
    """
    待办事项模型
    """
    TODO_TYPES = (
        ('APPROVAL', '审批事项'),
        ('TASK', '任务事项'),
        ('INVENTORY', '库存操作'),
        ('MAINTENANCE', '维保事项'),
        ('REPLACEMENT', '更换事项'),
        ('REPAIR', '维修事项'),
        ('ALLOCATION', '设备分配'),
        ('DISPOSAL', '报废处置'),
        ('REPORT', '报表事项'),
        ('OTHER', '其他事项'),
    )
    
    PRIORITY_CHOICES = (
        ('LOW', '低'),
        ('MEDIUM', '中'),
        ('HIGH', '高'),
        ('URGENT', '紧急'),
    )
    
    STATUS_CHOICES = (
        ('PENDING', '待处理'),
        ('IN_PROGRESS', '处理中'),
        ('COMPLETED', '已完成'),
        ('OVERDUE', '已逾期'),
        ('CANCELLED', '已取消'),
    )
    
    todo_no = models.CharField(max_length=50, unique=True, verbose_name='待办编号')
    type = models.CharField(max_length=20, choices=TODO_TYPES, verbose_name='待办类型')
    title = models.CharField(max_length=200, verbose_name='待办标题')
    description = models.TextField(blank=True, verbose_name='待办描述')
    
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                    related_name='assigned_todos', verbose_name='指派人')
    assignor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='assigned_by_todos', verbose_name='分配人')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='todos', verbose_name='所属部门')
    
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='MEDIUM', verbose_name='优先级')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING', verbose_name='状态')
    
    due_date = models.DateTimeField(null=True, blank=True, verbose_name='截止时间')
    reminder_days = models.IntegerField(default=1, help_text='提前提醒天数', verbose_name='提前提醒天数')
    reminder_sent = models.BooleanField(default=False, verbose_name='提醒是否已发送')
    
    reference_type = models.CharField(max_length=50, blank=True, verbose_name='关联业务类型')
    reference_id = models.IntegerField(null=True, blank=True, verbose_name='关联业务ID')
    reference_no = models.CharField(max_length=50, blank=True, verbose_name='关联业务编号')
    
    action_url = models.URLField(blank=True, verbose_name='操作链接')
    action_label = models.CharField(max_length=50, blank=True, verbose_name='操作按钮文字')
    
    progress = models.IntegerField(default=0, help_text='进度百分比', verbose_name='进度')
    result = models.TextField(blank=True, verbose_name='处理结果')
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='completed_todos', verbose_name='完成人')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    
    parent_todo = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='sub_todos', verbose_name='父待办事项')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '待办事项'
        verbose_name_plural = '待办事项管理'
        ordering = ['-priority', 'due_date', '-created_at']
    
    def __str__(self):
        return f"{self.todo_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.todo_no:
            from datetime import datetime
            today = datetime.now()
            count = TodoItem.objects.filter(created_at__year=today.year, 
                                            created_at__month=today.month).count() + 1
            self.todo_no = f"TODO{today.strftime('%Y%m%d')}{count:04d}"
        super().save(*args, **kwargs)
    
    def is_overdue(self):
        """
        检查是否逾期
        """
        if self.due_date and self.status == 'PENDING':
            from datetime import datetime
            return datetime.now() > self.due_date
        return False


class NotificationConfig(models.Model):
    """
    通知配置模型
    """
    NOTIFICATION_TYPES = (
        ('INVENTORY_LOW', '库存不足预警'),
        ('INVENTORY_HIGH', '库存过量预警'),
        ('BUDGET_WARNING', '预算预警'),
        ('BUDGET_OVER', '预算超支'),
        ('APPROVAL_PENDING', '待审批提醒'),
        ('APPROVAL_COMPLETED', '审批完成通知'),
        ('MAINTENANCE_DUE', '维保到期提醒'),
        ('REPLACEMENT_DUE', '更换到期提醒'),
        ('ISSUE_DUE', '领用到期提醒'),
        ('TASK_ASSIGNED', '任务分配通知'),
        ('TASK_DUE', '任务到期提醒'),
        ('SYSTEM_ANNOUNCEMENT', '系统公告'),
    )
    
    CHANNEL_CHOICES = (
        ('IN_APP', '站内消息'),
        ('EMAIL', '邮件'),
        ('SMS', '短信'),
        ('WECHAT', '微信'),
        ('PUSH', '推送通知'),
    )
    
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='notification_configs', verbose_name='用户')
    notification_type = models.CharField(max_length=50, choices=NOTIFICATION_TYPES, verbose_name='通知类型')
    
    is_enabled = models.BooleanField(default=True, verbose_name='是否启用')
    channels = models.CharField(max_length=200, default='IN_APP',
                                help_text='启用的通知渠道，多个渠道用逗号分隔', verbose_name='通知渠道')
    
    is_popup = models.BooleanField(default=True, verbose_name='是否弹窗提示')
    popup_priority = models.CharField(max_length=20, choices=[
        ('LOW', '低优先级不弹窗'),
        ('MEDIUM', '中及以上弹窗'),
        ('HIGH', '高及以上弹窗'),
        ('URGENT', '仅紧急弹窗'),
    ], default='MEDIUM', verbose_name='弹窗优先级')
    
    reminder_days = models.IntegerField(default=1, help_text='提前提醒天数', verbose_name='提前提醒天数')
    reminder_times = models.CharField(max_length=100, default='09:00',
                                        help_text='提醒时间点，多个时间用逗号分隔', verbose_name='提醒时间')
    
    sound_enabled = models.BooleanField(default=True, verbose_name='是否播放声音')
    vibration_enabled = models.BooleanField(default=True, verbose_name='是否震动')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '通知配置'
        verbose_name_plural = '通知配置管理'
        unique_together = ['user', 'notification_type']
        ordering = ['user', 'notification_type']
    
    def __str__(self):
        return f"{self.user.get_full_name()} - {self.get_notification_type_display()}"
    
    def get_channels_list(self):
        """
        获取启用的渠道列表
        """
        return [channel.strip() for channel in self.channels.split(',') if channel.strip()]


class AlertRecord(models.Model):
    """
    预警记录模型
    """
    ALERT_TYPES = (
        ('INVENTORY_LOW', '库存不足'),
        ('INVENTORY_HIGH', '库存过量'),
        ('BUDGET_WARNING', '预算预警'),
        ('BUDGET_OVER', '预算超支'),
        ('MAINTENANCE_OVERDUE', '维保逾期'),
        ('REPLACEMENT_OVERDUE', '更换逾期'),
        ('ISSUE_OVERDUE', '领用逾期'),
        ('TASK_OVERDUE', '任务逾期'),
        ('REPAIR_OVERDUE', '维修逾期'),
        ('ALLOCATION_RETURN_DUE', '分配归还到期'),
        ('WARRANTY_EXPIRY', '保修即将到期'),
        ('LIFESPAN_EXPIRY', '使用寿命到期'),
        ('EQUIPMENT_DAMAGED', '设备损坏'),
    )
    
    SEVERITY_LEVELS = (
        ('INFO', '信息'),
        ('WARNING', '警告'),
        ('DANGER', '危险'),
        ('CRITICAL', '严重'),
    )
    
    alert_no = models.CharField(max_length=50, unique=True, verbose_name='预警编号')
    type = models.CharField(max_length=50, choices=ALERT_TYPES, verbose_name='预警类型')
    severity = models.CharField(max_length=20, choices=SEVERITY_LEVELS, default='WARNING', verbose_name='严重程度')
    
    title = models.CharField(max_length=200, verbose_name='预警标题')
    message = models.TextField(verbose_name='预警消息')
    detail = models.TextField(blank=True, verbose_name='详细信息')
    
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name='alerts', verbose_name='所属部门')
    responsible_person = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                            related_name='responsible_alerts', verbose_name='责任人')
    
    reference_type = models.CharField(max_length=50, blank=True, verbose_name='关联业务类型')
    reference_id = models.IntegerField(null=True, blank=True, verbose_name='关联业务ID')
    reference_no = models.CharField(max_length=50, blank=True, verbose_name='关联业务编号')
    
    is_resolved = models.BooleanField(default=False, verbose_name='是否已处理')
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                        related_name='resolved_alerts', verbose_name='处理人')
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name='处理时间')
    resolution = models.TextField(blank=True, verbose_name='处理方案')
    
    action_url = models.URLField(blank=True, verbose_name='操作链接')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')
    
    class Meta:
        verbose_name = '预警记录'
        verbose_name_plural = '预警记录管理'
        ordering = ['-created_at', '-severity']
    
    def __str__(self):
        return f"{self.alert_no} - {self.title}"
    
    def save(self, *args, **kwargs):
        if not self.alert_no:
            from datetime import datetime
            today = datetime.now()
            count = AlertRecord.objects.filter(created_at__year=today.year, 
                                                created_at__month=today.month).count() + 1
            self.alert_no = f"ALT{today.strftime('%Y%m%d')}{count:04d}"
        super().save(*args, **kwargs)
