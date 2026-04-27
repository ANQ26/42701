from datetime import datetime, date, timedelta
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.routes import maintenance
from app.forms import MaintenanceForm
from app.models import Maintenance, Item, Inventory, User, ItemCategory, Notification


def create_notification(user_id, title, message, notification_type='info', related_type=None, related_id=None):
    notification = Notification(
        user_id=user_id,
        title=title,
        message=message,
        notification_type=notification_type,
        related_type=related_type,
        related_id=related_id
    )
    db.session.add(notification)
    db.session.commit()


@maintenance.route('/maintenances')
@login_required
def maintenances():
    maintenances = Maintenance.query.order_by(Maintenance.schedule_date.desc()).all()
    return render_template(
        'maintenance/maintenances.html',
        title='物资维保',
        maintenances=maintenances
    )


@maintenance.route('/maintenance/new', methods=['GET', 'POST'])
@login_required
def new_maintenance():
    form = MaintenanceForm()
    if form.validate_on_submit():
        maintenance = Maintenance(
            item_id=form.item_id.data,
            maintenance_type=form.maintenance_type.data,
            schedule_date=form.schedule_date.data,
            status='scheduled',
            notes=form.notes.data
        )
        db.session.add(maintenance)
        db.session.commit()
        flash('维保计划已创建。', 'success')
        return redirect(url_for('maintenance.maintenances'))

    return render_template(
        'maintenance/maintenance_form.html',
        title='新建维保计划',
        form=form,
        edit_mode=False
    )


@maintenance.route('/maintenance/<int:id>')
@login_required
def view_maintenance(id):
    maintenance = Maintenance.query.get_or_404(id)
    return render_template(
        'maintenance/maintenance_detail.html',
        title='维保详情',
        maintenance=maintenance
    )


@maintenance.route('/maintenance/<int:id>/start', methods=['POST'])
@login_required
def start_maintenance(id):
    maintenance = Maintenance.query.get_or_404(id)

    if maintenance.status != 'scheduled':
        flash('只能开始已计划的维保。', 'danger')
        return redirect(url_for('maintenance.view_maintenance', id=id))

    maintenance.status = 'in_progress'
    maintenance.performed_by_id = current_user.id
    db.session.commit()
    flash('维保已开始。', 'success')
    return redirect(url_for('maintenance.view_maintenance', id=id))


@maintenance.route('/maintenance/<int:id>/complete', methods=['POST'])
@login_required
def complete_maintenance(id):
    maintenance = Maintenance.query.get_or_404(id)

    if maintenance.status != 'in_progress':
        flash('只能完成进行中的维保。', 'danger')
        return redirect(url_for('maintenance.view_maintenance', id=id))

    maintenance.status = 'completed'
    maintenance.actual_date = date.today()

    item = Item.query.get(maintenance.item_id)
    if item and item.category:
        category = item.category
        if category.maintenance_interval_days > 0:
            next_date = date.today() + timedelta(days=category.maintenance_interval_days)
            maintenance.next_maintenance_date = next_date

            next_maintenance = Maintenance(
                item_id=maintenance.item_id,
                maintenance_type='routine',
                schedule_date=next_date,
                status='scheduled',
                notes='自动生成的定期维保'
            )
            db.session.add(next_maintenance)

    db.session.commit()
    flash('维保已完成。', 'success')
    return redirect(url_for('maintenance.view_maintenance', id=id))


@maintenance.route('/maintenance/overdue')
@login_required
def overdue_maintenances():
    today = date.today()
    overdue = Maintenance.query.filter(
        Maintenance.status != 'completed',
        Maintenance.schedule_date < today
    ).order_by(Maintenance.schedule_date).all()

    return render_template(
        'maintenance/overdue_maintenances.html',
        title='逾期维保',
        maintenances=overdue
    )


@maintenance.route('/maintenance/upcoming')
@login_required
def upcoming_maintenances():
    today = date.today()
    next_week = today + timedelta(days=7)
    upcoming = Maintenance.query.filter(
        Maintenance.status == 'scheduled',
        Maintenance.schedule_date >= today,
        Maintenance.schedule_date <= next_week
    ).order_by(Maintenance.schedule_date).all()

    return render_template(
        'maintenance/upcoming_maintenances.html',
        title='即将到期的维保',
        maintenances=upcoming
    )


@maintenance.route('/maintenance/usage/<int:item_id>', methods=['POST'])
@login_required
def record_usage(item_id):
    item = Item.query.get_or_404(item_id)

    inventory = Inventory.query.filter_by(item_id=item_id).first()
    if not inventory:
        flash('找不到该物资的库存记录。', 'danger')
        return redirect(url_for('main.items'))

    maintenances = Maintenance.query.filter_by(
        item_id=item_id,
        status='in_progress'
    ).all()

    if maintenances:
        for m in maintenances:
            m.usage_count += 1
    else:
        new_maintenance = Maintenance(
            item_id=item_id,
            maintenance_type='routine',
            schedule_date=date.today(),
            status='scheduled',
            usage_count=1,
            notes='自动记录使用频次'
        )
        db.session.add(new_maintenance)

    db.session.commit()
    flash('使用频次已记录。', 'success')
    return redirect(url_for('main.items'))


@maintenance.route('/generate_scheduled_maintenances')
@login_required
def generate_scheduled_maintenances():
    if not current_user.is_manager():
        flash('您没有权限生成定期维保计划。', 'danger')
        return redirect(url_for('maintenance.maintenances'))

    categories = ItemCategory.query.filter(ItemCategory.maintenance_interval_days > 0).all()

    today = date.today()
    generated_count = 0

    for category in categories:
        items = Item.query.filter_by(category_id=category.id).all()
        for item in items:
            existing = Maintenance.query.filter(
                Maintenance.item_id == item.id,
                Maintenance.status == 'scheduled',
                Maintenance.maintenance_type == 'routine'
            ).first()

            if not existing:
                next_date = today + timedelta(days=category.maintenance_interval_days)
                maintenance = Maintenance(
                    item_id=item.id,
                    maintenance_type='routine',
                    schedule_date=next_date,
                    status='scheduled',
                    notes=f'自动生成的定期维保（{category.maintenance_interval_days}天间隔）'
                )
                db.session.add(maintenance)
                generated_count += 1

    db.session.commit()
    flash(f'已生成 {generated_count} 个定期维保计划。', 'success')
    return redirect(url_for('maintenance.maintenances'))
