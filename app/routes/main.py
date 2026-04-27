from datetime import datetime
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.routes import main
from app.models import User, Department, Item, Inventory, PurchaseRequest, Requisition, WriteOff, Budget, Maintenance, Notification


@main.route('/')
@main.route('/index')
@login_required
def index():
    stats = {}
    stats['low_stock_items'] = Inventory.query.filter(Inventory.quantity <= Inventory.min_stock).count()
    stats['pending_requisitions'] = Requisition.query.filter_by(status='pending').count()
    stats['pending_write_offs'] = WriteOff.query.filter_by(status='pending').count()
    stats['overdue_maintenances'] = Maintenance.query.filter(
        Maintenance.status != 'completed',
        Maintenance.schedule_date < datetime.utcnow().date()
    ).count()
    stats['unread_notifications'] = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()

    recent_requisitions = Requisition.query.filter_by(
        requester_id=current_user.id
    ).order_by(Requisition.created_at.desc()).limit(5).all()

    recent_notifications = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).limit(5).all()

    return render_template(
        'main/index.html',
        title='首页',
        stats=stats,
        recent_requisitions=recent_requisitions,
        recent_notifications=recent_notifications
    )


@main.route('/departments')
@login_required
def departments():
    departments = Department.query.order_by(Department.name).all()
    return render_template('main/departments.html', title='部门管理', departments=departments)


@main.route('/users')
@login_required
def users():
    if not current_user.is_manager():
        flash('您没有权限访问此页面。', 'danger')
        return redirect(url_for('main.index'))
    users = User.query.order_by(User.name).all()
    return render_template('main/users.html', title='用户管理', users=users)


@main.route('/items')
@login_required
def items():
    items = Item.query.order_by(Item.name).all()
    return render_template('main/items.html', title='物资管理', items=items)


@main.route('/inventory')
@login_required
def inventory():
    inventories = Inventory.query.order_by(Inventory.id).all()
    return render_template('main/inventory.html', title='库存管理', inventories=inventories)
