from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField, SelectField, IntegerField, \
    FloatField, TextAreaField, DateField, DateTimeField
from wtforms.validators import ValidationError, DataRequired, Email, EqualTo, Length, NumberRange
from app.models import User, Department, ItemCategory, Item


class LoginForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired()])
    password = PasswordField('密码', validators=[DataRequired()])
    remember_me = BooleanField('记住我')
    submit = SubmitField('登录')


class RegistrationForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(min=4, max=20)])
    password = PasswordField('密码', validators=[DataRequired()])
    password2 = PasswordField('重复密码', validators=[DataRequired(), EqualTo('password')])
    name = StringField('姓名', validators=[DataRequired()])
    email = StringField('邮箱', validators=[DataRequired(), Email()])
    phone = StringField('电话')
    role = SelectField('角色', choices=[('staff', '教职工'), ('approver', '审批人'), ('manager', '管理员'), ('admin', '超级管理员')])
    department_id = SelectField('部门', coerce=int, validators=[DataRequired()])
    submit = SubmitField('注册')

    def __init__(self, *args, **kwargs):
        super(RegistrationForm, self).__init__(*args, **kwargs)
        self.department_id.choices = [(d.id, d.name) for d in Department.query.order_by(Department.name).all()]

    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user is not None:
            raise ValidationError('该用户名已被使用。')

    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user is not None:
            raise ValidationError('该邮箱已被注册。')


class UserEditForm(FlaskForm):
    name = StringField('姓名', validators=[DataRequired()])
    email = StringField('邮箱', validators=[DataRequired(), Email()])
    phone = StringField('电话')
    role = SelectField('角色', choices=[('staff', '教职工'), ('approver', '审批人'), ('manager', '管理员'), ('admin', '超级管理员')])
    department_id = SelectField('部门', coerce=int, validators=[DataRequired()])
    submit = SubmitField('保存')

    def __init__(self, original_username, *args, **kwargs):
        super(UserEditForm, self).__init__(*args, **kwargs)
        self.original_username = original_username
        self.department_id.choices = [(d.id, d.name) for d in Department.query.order_by(Department.name).all()]


class PasswordResetForm(FlaskForm):
    password = PasswordField('新密码', validators=[DataRequired()])
    password2 = PasswordField('重复密码', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('重置密码')


class DepartmentForm(FlaskForm):
    name = StringField('部门名称', validators=[DataRequired()])
    code = StringField('部门代码', validators=[DataRequired()])
    description = TextAreaField('描述')
    parent_id = SelectField('上级部门', coerce=int, choices=[])
    submit = SubmitField('保存')

    def __init__(self, *args, **kwargs):
        super(DepartmentForm, self).__init__(*args, **kwargs)
        self.parent_id.choices = [(0, '无')] + [(d.id, d.name) for d in Department.query.order_by(Department.name).all()]


class ItemCategoryForm(FlaskForm):
    name = StringField('分类名称', validators=[DataRequired()])
    code = StringField('分类代码', validators=[DataRequired()])
    description = TextAreaField('描述')
    parent_id = SelectField('上级分类', coerce=int, choices=[])
    replacement_cycle_days = IntegerField('更换周期（天）', validators=[NumberRange(min=0)])
    maintenance_interval_days = IntegerField('维保间隔（天）', validators=[NumberRange(min=0)])
    submit = SubmitField('保存')

    def __init__(self, *args, **kwargs):
        super(ItemCategoryForm, self).__init__(*args, **kwargs)
        self.parent_id.choices = [(0, '无')] + [(c.id, c.name) for c in ItemCategory.query.order_by(ItemCategory.name).all()]


class ItemForm(FlaskForm):
    name = StringField('物资名称', validators=[DataRequired()])
    code = StringField('物资代码', validators=[DataRequired()])
    category_id = SelectField('物资分类', coerce=int, validators=[DataRequired()])
    unit = StringField('单位', validators=[DataRequired()])
    specifications = StringField('规格型号')
    model = StringField('型号')
    brand = StringField('品牌')
    unit_price = FloatField('单价', validators=[NumberRange(min=0)])
    min_stock = IntegerField('最小库存', validators=[NumberRange(min=0)])
    max_stock = IntegerField('最大库存', validators=[NumberRange(min=0)])
    description = TextAreaField('描述')
    submit = SubmitField('保存')

    def __init__(self, *args, **kwargs):
        super(ItemForm, self).__init__(*args, **kwargs)
        self.category_id.choices = [(c.id, c.name) for c in ItemCategory.query.order_by(ItemCategory.name).all()]


class InventoryForm(FlaskForm):
    item_id = SelectField('物资', coerce=int, validators=[DataRequired()])
    warehouse = StringField('仓库', validators=[DataRequired()])
    location = StringField('库位')
    quantity = IntegerField('数量', validators=[NumberRange(min=0)])
    min_stock = IntegerField('最小库存', validators=[NumberRange(min=0)])
    submit = SubmitField('保存')

    def __init__(self, *args, **kwargs):
        super(InventoryForm, self).__init__(*args, **kwargs)
        self.item_id.choices = [(i.id, f'{i.code} - {i.name}') for i in Item.query.order_by(Item.name).all()]


class PurchaseRequestForm(FlaskForm):
    item_id = SelectField('物资', coerce=int, validators=[DataRequired()])
    quantity = IntegerField('数量', validators=[DataRequired(), NumberRange(min=1)])
    estimated_price = FloatField('预估单价', validators=[NumberRange(min=0)])
    purpose = TextAreaField('采购用途', validators=[DataRequired()])
    priority = SelectField('优先级', choices=[('low', '低'), ('normal', '普通'), ('high', '高'), ('urgent', '紧急')])
    submit = SubmitField('提交申请')

    def __init__(self, *args, **kwargs):
        super(PurchaseRequestForm, self).__init__(*args, **kwargs)
        self.item_id.choices = [(i.id, f'{i.code} - {i.name}') for i in Item.query.order_by(Item.name).all()]


class PurchaseOrderForm(FlaskForm):
    order_number = StringField('订单编号', validators=[DataRequired()])
    supplier = StringField('供应商')
    quantity = IntegerField('数量', validators=[DataRequired(), NumberRange(min=1)])
    unit_price = FloatField('单价', validators=[NumberRange(min=0)])
    status = SelectField('状态', choices=[('draft', '草稿'), ('ordered', '已下单'), ('received', '已收货')])
    ordered_at = DateField('下单日期')
    notes = TextAreaField('备注')
    submit = SubmitField('保存')


class RequisitionForm(FlaskForm):
    item_id = SelectField('物资', coerce=int, validators=[DataRequired()])
    quantity = IntegerField('数量', validators=[DataRequired(), NumberRange(min=1)])
    purpose = TextAreaField('用途说明', validators=[DataRequired()])
    usage_days = IntegerField('预计使用天数', validators=[NumberRange(min=1)])
    submit = SubmitField('提交申请')

    def __init__(self, *args, **kwargs):
        super(RequisitionForm, self).__init__(*args, **kwargs)
        self.item_id.choices = [(i.id, f'{i.code} - {i.name}') for i in Item.query.order_by(Item.name).all()]


class ReturnForm(FlaskForm):
    quantity = IntegerField('归还数量', validators=[DataRequired(), NumberRange(min=1)])
    condition = SelectField('归还状态', choices=[('good', '完好'), ('damaged', '损坏'), ('lost', '丢失')])
    notes = TextAreaField('备注')
    submit = SubmitField('提交归还')


class TransferForm(FlaskForm):
    item_id = SelectField('物资', coerce=int, validators=[DataRequired()])
    to_department_id = SelectField('调入部门', coerce=int, validators=[DataRequired()])
    quantity = IntegerField('调拨数量', validators=[DataRequired(), NumberRange(min=1)])
    reason = TextAreaField('调拨原因', validators=[DataRequired()])
    submit = SubmitField('提交调拨')

    def __init__(self, *args, **kwargs):
        super(TransferForm, self).__init__(*args, **kwargs)
        self.item_id.choices = [(i.id, f'{i.code} - {i.name}') for i in Item.query.order_by(Item.name).all()]
        self.to_department_id.choices = [(d.id, d.name) for d in Department.query.order_by(Department.name).all()]


class WriteOffForm(FlaskForm):
    item_id = SelectField('物资', coerce=int, validators=[DataRequired()])
    quantity = IntegerField('核销数量', validators=[DataRequired(), NumberRange(min=1)])
    reason = TextAreaField('核销原因', validators=[DataRequired()])
    loss_type = SelectField('损耗类型', choices=[('normal', '正常损耗'), ('abnormal', '异常损耗')])
    submit = SubmitField('提交核销')

    def __init__(self, *args, **kwargs):
        super(WriteOffForm, self).__init__(*args, **kwargs)
        self.item_id.choices = [(i.id, f'{i.code} - {i.name}') for i in Item.query.order_by(Item.name).all()]


class BudgetForm(FlaskForm):
    department_id = SelectField('部门', coerce=int, validators=[DataRequired()])
    year = IntegerField('年份', validators=[DataRequired(), NumberRange(min=2000, max=2100)])
    amount = FloatField('预算金额', validators=[NumberRange(min=0)])
    submit = SubmitField('保存')

    def __init__(self, *args, **kwargs):
        super(BudgetForm, self).__init__(*args, **kwargs)
        self.department_id.choices = [(d.id, d.name) for d in Department.query.order_by(Department.name).all()]


class AuditForm(FlaskForm):
    audit_number = StringField('盘点单号', validators=[DataRequired()])
    department_id = SelectField('部门', coerce=int, validators=[DataRequired()])
    audit_type = SelectField('盘点类型', choices=[('normal', '常规盘点'), ('annual', '年度盘点'), ('special', '专项盘点')])
    planned_date = DateField('计划日期', validators=[DataRequired()])
    auditor_id = SelectField('盘点人', coerce=int, validators=[DataRequired()])
    notes = TextAreaField('备注')
    submit = SubmitField('保存')

    def __init__(self, *args, **kwargs):
        super(AuditForm, self).__init__(*args, **kwargs)
        self.department_id.choices = [(d.id, d.name) for d in Department.query.order_by(Department.name).all()]
        self.auditor_id.choices = [(u.id, u.name) for u in User.query.order_by(User.name).all()]


class MaintenanceForm(FlaskForm):
    item_id = SelectField('物资', coerce=int, validators=[DataRequired()])
    maintenance_type = SelectField('维保类型', choices=[('routine', '例行维保'), ('corrective', '故障修复'), ('preventive', '预防性维保')])
    schedule_date = DateField('计划日期', validators=[DataRequired()])
    notes = TextAreaField('备注')
    submit = SubmitField('保存')

    def __init__(self, *args, **kwargs):
        super(MaintenanceForm, self).__init__(*args, **kwargs)
        self.item_id.choices = [(i.id, f'{i.code} - {i.name}') for i in Item.query.order_by(Item.name).all()]


class NotificationForm(FlaskForm):
    user_id = SelectField('接收人', coerce=int, validators=[DataRequired()])
    title = StringField('标题', validators=[DataRequired()])
    message = TextAreaField('消息内容', validators=[DataRequired()])
    notification_type = SelectField('消息类型', choices=[('info', '信息'), ('warning', '警告'), ('error', '错误'), ('success', '成功')])
    submit = SubmitField('发送')

    def __init__(self, *args, **kwargs):
        super(NotificationForm, self).__init__(*args, **kwargs)
        self.user_id.choices = [(u.id, u.name) for u in User.query.order_by(User.name).all()]


class ApprovalForm(FlaskForm):
    decision = SelectField('审批意见', choices=[('approve', '同意'), ('reject', '驳回')], validators=[DataRequired()])
    rejection_reason = TextAreaField('驳回原因')
    submit = SubmitField('提交审批')


class AuditItemForm(FlaskForm):
    actual_quantity = IntegerField('实际数量', validators=[DataRequired(), NumberRange(min=0)])
    discrepancy_reason = TextAreaField('差异原因')
    submit = SubmitField('保存')
