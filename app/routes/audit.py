from datetime import datetime, date
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.routes import audit
from app.forms import AuditForm, AuditItemForm
from app.models import Audit, AuditItem, Department, User, Item, Inventory, Requisition, Transfer, WriteOff, Notification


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


@audit.route('/audits')
@login_required
def audits():
    if current_user.is_manager():
        audits = Audit.query.order_by(Audit.created_at.desc()).all()
    else:
        audits = Audit.query.filter_by(
            department_id=current_user.department_id
        ).order_by(Audit.created_at.desc()).all()

    return render_template(
        'audit/audits.html',
        title='物资盘点',
        audits=audits
    )


@audit.route('/audit/new', methods=['GET', 'POST'])
@login_required
def new_audit():
    if not current_user.is_manager():
        flash('您没有创建盘点的权限。', 'danger')
        return redirect(url_for('audit.audits'))

    form = AuditForm()
    if form.validate_on_submit():
        audit = Audit(
            audit_number=form.audit_number.data,
            department_id=form.department_id.data,
            audit_type=form.audit_type.data,
            status='draft',
            planned_date=form.planned_date.data,
            auditor_id=form.auditor_id.data,
            notes=form.notes.data
        )
        db.session.add(audit)
        db.session.commit()
        flash('盘点任务已创建。', 'success')

        create_notification(
            form.auditor_id.data,
            '新盘点任务',
            f'您有新的盘点任务：{audit.audit_number}',
            'info',
            'audit',
            audit.id
        )

        return redirect(url_for('audit.audits'))

    form.audit_number.data = f'AUD-{datetime.utcnow().strftime("%Y%m%d%H%M%S")}'
    return render_template(
        'audit/audit_form.html',
        title='新建盘点',
        form=form,
        edit_mode=False
    )


@audit.route('/audit/<int:id>')
@login_required
def view_audit(id):
    audit = Audit.query.get_or_404(id)
    audit_items = AuditItem.query.filter_by(audit_id=id).all()

    return render_template(
        'audit/audit_detail.html',
        title='盘点详情',
        audit=audit,
        audit_items=audit_items
    )


@audit.route('/audit/<int:id>/start', methods=['POST'])
@login_required
def start_audit(id):
    audit = Audit.query.get_or_404(id)

    if audit.status != 'draft':
        flash('只能开始草稿状态的盘点。', 'danger')
        return redirect(url_for('audit.view_audit', id=id))

    audit.status = 'in_progress'

    inventories = Inventory.query.all()
    for inventory in inventories:
        audit_item = AuditItem(
            audit_id=id,
            item_id=inventory.item_id,
            inventory_id=inventory.id,
            expected_quantity=inventory.quantity,
            actual_quantity=inventory.quantity,
            surplus_quantity=0,
            deficit_quantity=0
        )
        db.session.add(audit_item)

    db.session.commit()
    flash('盘点已开始。', 'success')
    return redirect(url_for('audit.view_audit', id=id))


@audit.route('/audit_item/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_audit_item(id):
    audit_item = AuditItem.query.get_or_404(id)
    audit = Audit.query.get(audit_item.audit_id)

    if audit.status != 'in_progress':
        flash('只能在盘点进行中修改盘点项。', 'danger')
        return redirect(url_for('audit.view_audit', id=audit.id))

    form = AuditItemForm()

    if form.validate_on_submit():
        audit_item.actual_quantity = form.actual_quantity.data
        audit_item.discrepancy_reason = form.discrepancy_reason.data

        if audit_item.actual_quantity > audit_item.expected_quantity:
            audit_item.surplus_quantity = audit_item.actual_quantity - audit_item.expected_quantity
            audit_item.deficit_quantity = 0
        elif audit_item.actual_quantity < audit_item.expected_quantity:
            audit_item.deficit_quantity = audit_item.expected_quantity - audit_item.actual_quantity
            audit_item.surplus_quantity = 0
        else:
            audit_item.surplus_quantity = 0
            audit_item.deficit_quantity = 0

        db.session.commit()
        flash('盘点项已更新。', 'success')
        return redirect(url_for('audit.view_audit', id=audit.id))

    elif request.method == 'GET':
        form.actual_quantity.data = audit_item.actual_quantity
        form.discrepancy_reason.data = audit_item.discrepancy_reason

    return render_template(
        'audit/audit_item_form.html',
        title='编辑盘点项',
        form=form,
        audit_item=audit_item,
        audit=audit
    )


@audit.route('/audit/<int:id>/complete', methods=['POST'])
@login_required
def complete_audit(id):
    if not current_user.is_manager():
        flash('您没有完成盘点的权限。', 'danger')
        return redirect(url_for('audit.view_audit', id=id))

    audit = Audit.query.get_or_404(id)

    if audit.status != 'in_progress':
        flash('只能完成进行中的盘点。', 'danger')
        return redirect(url_for('audit.view_audit', id=id))

    audit.status = 'completed'
    audit.actual_date = date.today()
    db.session.commit()
    flash('盘点已完成。', 'success')

    approvers = User.query.filter(User.role.in_(['admin', 'manager'])).all()
    for approver in approvers:
        create_notification(
            approver.id,
            '盘点完成',
            f'盘点 {audit.audit_number} 已完成，请查看盘盈盘亏报告。',
            'info',
            'audit',
            audit.id
        )

    return redirect(url_for('audit.view_audit', id=id))


@audit.route('/audit/<int:id>/report')
@login_required
def audit_report(id):
    audit = Audit.query.get_or_404(id)
    audit_items = AuditItem.query.filter_by(audit_id=id).all()

    surplus_items = [item for item in audit_items if item.is_surplus()]
    deficit_items = [item for item in audit_items if item.is_deficit()]

    surplus_total = audit.get_surplus_total()
    deficit_total = audit.get_deficit_total()

    return render_template(
        'audit/audit_report.html',
        title='盘点报告',
        audit=audit,
        surplus_items=surplus_items,
        deficit_items=deficit_items,
        surplus_total=surplus_total,
        deficit_total=deficit_total
    )


@audit.route('/item_tracking/<int:item_id>')
@login_required
def item_tracking(item_id):
    item = Item.query.get_or_404(item_id)

    requisitions = Requisition.query.filter_by(item_id=item_id).order_by(Requisition.created_at.desc()).all()
    transfers = Transfer.query.filter_by(item_id=item_id).order_by(Transfer.created_at.desc()).all()
    write_offs = WriteOff.query.filter_by(item_id=item_id).order_by(WriteOff.created_at.desc()).all()

    return render_template(
        'audit/item_tracking.html',
        title='物资流向追踪',
        item=item,
        requisitions=requisitions,
        transfers=transfers,
        write_offs=write_offs
    )
