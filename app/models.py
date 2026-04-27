from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db, login_manager


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    role = db.Column(db.String(20), nullable=False, default='staff')
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_admin(self):
        return self.role == 'admin'

    def is_manager(self):
        return self.role in ['admin', 'manager']

    def is_approver(self):
        return self.role in ['admin', 'manager', 'approver']

    def __repr__(self):
        return f'<User {self.username}>'


class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    description = db.Column(db.Text)
    parent_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    users = db.relationship('User', backref='department', lazy='dynamic')
    budgets = db.relationship('Budget', backref='department', lazy='dynamic')
    requisitions = db.relationship('Requisition', backref='department', lazy='dynamic')
    audits = db.relationship('Audit', backref='department', lazy='dynamic')
    parent = db.relationship('Department', remote_side=[id], backref='children')

    def __repr__(self):
        return f'<Department {self.name}>'


class ItemCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    description = db.Column(db.Text)
    parent_id = db.Column(db.Integer, db.ForeignKey('item_category.id'))
    replacement_cycle_days = db.Column(db.Integer, default=0)
    maintenance_interval_days = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    items = db.relationship('Item', backref='category', lazy='dynamic')
    parent = db.relationship('ItemCategory', remote_side=[id], backref='children')

    def __repr__(self):
        return f'<ItemCategory {self.name}>'


class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('item_category.id'), nullable=False)
    unit = db.Column(db.String(20), nullable=False)
    specifications = db.Column(db.String(200))
    model = db.Column(db.String(100))
    brand = db.Column(db.String(100))
    unit_price = db.Column(db.Float, default=0.0)
    min_stock = db.Column(db.Integer, default=0)
    max_stock = db.Column(db.Integer, default=0)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    inventories = db.relationship('Inventory', backref='item', lazy='dynamic')
    purchase_requests = db.relationship('PurchaseRequest', backref='item', lazy='dynamic')
    purchase_orders = db.relationship('PurchaseOrder', backref='item', lazy='dynamic')
    requisitions = db.relationship('Requisition', backref='item', lazy='dynamic')
    returns = db.relationship('Return', backref='item', lazy='dynamic')
    transfers = db.relationship('Transfer', backref='item', lazy='dynamic')
    write_offs = db.relationship('WriteOff', backref='item', lazy='dynamic')
    maintenances = db.relationship('Maintenance', backref='item', lazy='dynamic')

    def __repr__(self):
        return f'<Item {self.name}>'


class Inventory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    warehouse = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(100))
    quantity = db.Column(db.Integer, default=0)
    min_stock = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def is_low_stock(self):
        return self.quantity <= self.min_stock

    def __repr__(self):
        return f'<Inventory Item: {self.item_id}, Quantity: {self.quantity}>'


class PurchaseRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    estimated_price = db.Column(db.Float, default=0.0)
    purpose = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    priority = db.Column(db.String(20), default='normal')
    rejection_reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    requester = db.relationship('User', backref='purchase_requests')

    def is_pending(self):
        return self.status == 'pending'

    def is_approved(self):
        return self.status == 'approved'

    def is_rejected(self):
        return self.status == 'rejected'

    def __repr__(self):
        return f'<PurchaseRequest {self.id}>'


class PurchaseOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    purchase_request_id = db.Column(db.Integer, db.ForeignKey('purchase_request.id'))
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    order_number = db.Column(db.String(50), unique=True, nullable=False)
    supplier = db.Column(db.String(100))
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Float, default=0.0)
    total_price = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(20), default='draft')
    ordered_at = db.Column(db.DateTime)
    received_at = db.Column(db.DateTime)
    received_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    purchase_request = db.relationship('PurchaseRequest', backref='purchase_orders')
    received_by = db.relationship('User', backref='received_purchase_orders')

    def is_draft(self):
        return self.status == 'draft'

    def is_ordered(self):
        return self.status == 'ordered'

    def is_received(self):
        return self.status == 'received'

    def __repr__(self):
        return f'<PurchaseOrder {self.order_number}>'


class Requisition(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    purpose = db.Column(db.Text)
    usage_days = db.Column(db.Integer, default=30)
    expected_return_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='pending')
    rejection_reason = db.Column(db.Text)
    approved_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_at = db.Column(db.DateTime)
    issued_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    issued_at = db.Column(db.DateTime)
    actual_return_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    requester = db.relationship('User', foreign_keys=[requester_id], backref='requisitions')
    approved_by = db.relationship('User', foreign_keys=[approved_by_id], backref='approved_requisitions')
    issued_by = db.relationship('User', foreign_keys=[issued_by_id], backref='issued_requisitions')

    def is_pending(self):
        return self.status == 'pending'

    def is_approved(self):
        return self.status == 'approved'

    def is_issued(self):
        return self.status == 'issued'

    def is_returned(self):
        return self.status == 'returned'

    def is_rejected(self):
        return self.status == 'rejected'

    def is_overdue(self):
        if self.expected_return_date and self.status != 'returned':
            return datetime.utcnow().date() > self.expected_return_date
        return False

    def __repr__(self):
        return f'<Requisition {self.id}>'


class Return(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    requisition_id = db.Column(db.Integer, db.ForeignKey('requisition.id'), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    returner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    condition = db.Column(db.String(20), default='good')
    notes = db.Column(db.Text)
    received_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    received_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    requisition = db.relationship('Requisition', backref='returns')
    returner = db.relationship('User', foreign_keys=[returner_id], backref='returns')
    received_by = db.relationship('User', foreign_keys=[received_by_id], backref='received_returns')

    def is_good(self):
        return self.condition == 'good'

    def is_damaged(self):
        return self.condition == 'damaged'

    def is_lost(self):
        return self.condition == 'lost'

    def __repr__(self):
        return f'<Return {self.id}>'


class Transfer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    from_department_id = db.Column(db.Integer, db.ForeignKey('department.id'), nullable=False)
    to_department_id = db.Column(db.Integer, db.ForeignKey('department.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    rejection_reason = db.Column(db.Text)
    requested_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    approved_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_at = db.Column(db.DateTime)
    transferred_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    item = db.relationship('Item', backref='transfers')
    from_department = db.relationship('Department', foreign_keys=[from_department_id], backref='outgoing_transfers')
    to_department = db.relationship('Department', foreign_keys=[to_department_id], backref='incoming_transfers')
    requested_by = db.relationship('User', foreign_keys=[requested_by_id], backref='requested_transfers')
    approved_by = db.relationship('User', foreign_keys=[approved_by_id], backref='approved_transfers')

    def is_pending(self):
        return self.status == 'pending'

    def is_approved(self):
        return self.status == 'approved'

    def is_transferred(self):
        return self.status == 'transferred'

    def is_rejected(self):
        return self.status == 'rejected'

    def __repr__(self):
        return f'<Transfer {self.id}>'


class WriteOff(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.Text, nullable=False)
    loss_type = db.Column(db.String(20), default='normal')
    status = db.Column(db.String(20), default='pending')
    rejection_reason = db.Column(db.Text)
    requested_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    approved_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_at = db.Column(db.DateTime)
    written_off_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    item = db.relationship('Item', backref='write_offs')
    requested_by = db.relationship('User', foreign_keys=[requested_by_id], backref='requested_write_offs')
    approved_by = db.relationship('User', foreign_keys=[approved_by_id], backref='approved_write_offs')

    def is_pending(self):
        return self.status == 'pending'

    def is_approved(self):
        return self.status == 'approved'

    def is_written_off(self):
        return self.status == 'written_off'

    def is_rejected(self):
        return self.status == 'rejected'

    def __repr__(self):
        return f'<WriteOff {self.id}>'


class Budget(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    amount = db.Column(db.Float, default=0.0)
    used_amount = db.Column(db.Float, default=0.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def remaining_amount(self):
        return self.amount - self.used_amount

    def is_over_budget(self):
        return self.used_amount > self.amount

    def get_usage_percentage(self):
        if self.amount == 0:
            return 0.0
        return (self.used_amount / self.amount) * 100

    def __repr__(self):
        return f'<Budget Department: {self.department_id}, Year: {self.year}>'


class Audit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    audit_number = db.Column(db.String(50), unique=True, nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'), nullable=False)
    audit_type = db.Column(db.String(20), default='normal')
    status = db.Column(db.String(20), default='draft')
    planned_date = db.Column(db.Date)
    actual_date = db.Column(db.Date)
    auditor_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    department = db.relationship('Department', backref='audits')
    auditor = db.relationship('User', backref='audits')
    audit_items = db.relationship('AuditItem', backref='audit', lazy='dynamic')

    def is_draft(self):
        return self.status == 'draft'

    def is_in_progress(self):
        return self.status == 'in_progress'

    def is_completed(self):
        return self.status == 'completed'

    def get_surplus_total(self):
        return sum(item.surplus_quantity for item in self.audit_items.all())

    def get_deficit_total(self):
        return sum(item.deficit_quantity for item in self.audit_items.all())

    def __repr__(self):
        return f'<Audit {self.audit_number}>'


class AuditItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    audit_id = db.Column(db.Integer, db.ForeignKey('audit.id'), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    inventory_id = db.Column(db.Integer, db.ForeignKey('inventory.id'))
    expected_quantity = db.Column(db.Integer, nullable=False)
    actual_quantity = db.Column(db.Integer, nullable=False)
    surplus_quantity = db.Column(db.Integer, default=0)
    deficit_quantity = db.Column(db.Integer, default=0)
    discrepancy_reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    item = db.relationship('Item', backref='audit_items')
    inventory = db.relationship('Inventory', backref='audit_items')

    def has_discrepancy(self):
        return self.surplus_quantity > 0 or self.deficit_quantity > 0

    def is_surplus(self):
        return self.surplus_quantity > 0

    def is_deficit(self):
        return self.deficit_quantity > 0

    def __repr__(self):
        return f'<AuditItem Audit: {self.audit_id}, Item: {self.item_id}>'


class Maintenance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    inventory_id = db.Column(db.Integer, db.ForeignKey('inventory.id'))
    maintenance_type = db.Column(db.String(20), default='routine')
    schedule_date = db.Column(db.Date, nullable=False)
    actual_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='scheduled')
    performed_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    notes = db.Column(db.Text)
    usage_count = db.Column(db.Integer, default=0)
    loss_condition = db.Column(db.String(20), default='good')
    loss_notes = db.Column(db.Text)
    next_maintenance_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    item = db.relationship('Item', backref='maintenances')
    inventory = db.relationship('Inventory', backref='maintenances')
    performed_by = db.relationship('User', backref='maintenances')

    def is_scheduled(self):
        return self.status == 'scheduled'

    def is_in_progress(self):
        return self.status == 'in_progress'

    def is_completed(self):
        return self.status == 'completed'

    def is_overdue(self):
        if self.schedule_date and self.status != 'completed':
            return datetime.utcnow().date() > self.schedule_date
        return False

    def __repr__(self):
        return f'<Maintenance Item: {self.item_id}, Date: {self.schedule_date}>'


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(20), default='info')
    related_type = db.Column(db.String(20))
    related_id = db.Column(db.Integer)
    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref='notifications')

    def mark_as_read(self):
        self.is_read = True
        self.read_at = datetime.utcnow()

    def is_unread(self):
        return not self.is_read

    def is_info(self):
        return self.notification_type == 'info'

    def is_warning(self):
        return self.notification_type == 'warning'

    def is_error(self):
        return self.notification_type == 'error'

    def is_success(self):
        return self.notification_type == 'success'

    def __repr__(self):
        return f'<Notification User: {self.user_id}, Title: {self.title}>'
