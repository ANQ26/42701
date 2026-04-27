from datetime import datetime, date
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.routes import inventory
from app.forms import PurchaseRequestForm, PurchaseOrderForm, RequisitionForm, ReturnForm, \
    TransferForm, WriteOffForm, ApprovalForm
from app.models import PurchaseRequest, PurchaseOrder, Requisition, Return, Transfer, WriteOff, \
    Item, Inventory, User, Department, Notification, Budget


def check_budget_availability(department_id, item_id, quantity):
    item = Item.query.get_or_404(item_id)
    estimated_cost = item.unit_price * quantity

    current_year = datetime.utcnow().year
    budget = Budget.query.filter_by(
        department_id=department_id,
        year=current_year
    ).first()

    if not budget:
        return True, False, 0

    remaining = budget.remaining_amount()
    is_over_budget = remaining < estimated_cost
    return True, is_over_budget, estimated_cost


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


@inventory.route('/purchase_requests')
@login_required
def purchase_requests():
    purchase_requests = PurchaseRequest.query.order_by(PurchaseRequest.created_at.desc()).all()
    return render_template(
        'inventory/purchase_requests.html',
        title='采购申请',
        purchase_requests=purchase_requests
    )


@inventory.route('/purchase_request/new', methods=['GET', 'POST'])
@login_required
def new_purchase_request():
    form = PurchaseRequestForm()
    if form.validate_on_submit():
        purchase_request = PurchaseRequest(
            item_id=form.item_id.data,
            requester_id=current_user.id,
            quantity=form.quantity.data,
            estimated_price=form.estimated_price.data,
            purpose=form.purpose.data,
            priority=form.priority.data
        )
        db.session.add(purchase_request)
        db.session.commit()
        flash('采购申请已提交。', 'success')

        approvers = User.query.filter(User.role.in_(['admin', 'manager', 'approver'])).all()
        for approver in approvers:
            create_notification(
                approver.id,
                '新采购申请待审批',
                f'有新的采购申请需要您审批，申请ID: {purchase_request.id}',
                'info',
                'purchase_request',
                purchase_request.id
            )

        return redirect(url_for('inventory.purchase_requests'))
    return render_template(
        'inventory/purchase_request_form.html',
        title='新建采购申请',
        form=form,
        edit_mode=False
    )


@inventory.route('/purchase_request/<int:id>')
@login_required
def view_purchase_request(id):
    purchase_request = PurchaseRequest.query.get_or_404(id)
    return render_template(
        'inventory/purchase_request_detail.html',
        title='采购申请详情',
        purchase_request=purchase_request
    )


@inventory.route('/purchase_request/<int:id>/approve', methods=['GET', 'POST'])
@login_required
def approve_purchase_request(id):
    if not current_user.is_approver():
        flash('您没有审批权限。', 'danger')
        return redirect(url_for('inventory.purchase_requests'))

    purchase_request = PurchaseRequest.query.get_or_404(id)
    form = ApprovalForm()

    if form.validate_on_submit():
        if form.decision.data == 'approve':
            purchase_request.status = 'approved'
            flash('采购申请已批准。', 'success')

            create_notification(
                purchase_request.requester_id,
                '采购申请已批准',
                f'您的采购申请 (ID: {purchase_request.id}) 已被批准。',
                'success',
                'purchase_request',
                purchase_request.id
            )
        else:
            purchase_request.status = 'rejected'
            purchase_request.rejection_reason = form.rejection_reason.data
            flash('采购申请已驳回。', 'warning')

            create_notification(
                purchase_request.requester_id,
                '采购申请被驳回',
                f'您的采购申请 (ID: {purchase_request.id}) 被驳回。原因: {form.rejection_reason.data}',
                'error',
                'purchase_request',
                purchase_request.id
            )

        db.session.commit()
        return redirect(url_for('inventory.view_purchase_request', id=id))

    return render_template(
        'inventory/purchase_request_approve.html',
        title='审批采购申请',
        form=form,
        purchase_request=purchase_request
    )


@inventory.route('/purchase_orders')
@login_required
def purchase_orders():
    purchase_orders = PurchaseOrder.query.order_by(PurchaseOrder.created_at.desc()).all()
    return render_template(
        'inventory/purchase_orders.html',
        title='采购订单',
        purchase_orders=purchase_orders
    )


@inventory.route('/purchase_order/new', methods=['GET', 'POST'])
@login_required
def new_purchase_order():
    purchase_request_id = request.args.get('pr_id', type=int)
    purchase_request = None
    if purchase_request_id:
        purchase_request = PurchaseRequest.query.get(purchase_request_id)

    form = PurchaseOrderForm()

    if purchase_request:
        form.order_number.data = f'PO-{datetime.utcnow().strftime("%Y%m%d%H%M%S")}'

    if form.validate_on_submit():
        purchase_order = PurchaseOrder(
            purchase_request_id=purchase_request_id if purchase_request_id else None,
            item_id=purchase_request.item_id if purchase_request else form.item_id.data,
            order_number=form.order_number.data,
            supplier=form.supplier.data,
            quantity=form.quantity.data,
            unit_price=form.unit_price.data,
            total_price=form.quantity.data * form.unit_price.data,
            status=form.status.data,
            ordered_at=form.ordered_at.data,
            notes=form.notes.data
        )
        db.session.add(purchase_order)
        db.session.commit()
        flash('采购订单已创建。', 'success')
        return redirect(url_for('inventory.purchase_orders'))

    return render_template(
        'inventory/purchase_order_form.html',
        title='新建采购订单',
        form=form,
        purchase_request=purchase_request,
        edit_mode=False
    )


@inventory.route('/purchase_order/<int:id>/receive', methods=['POST'])
@login_required
def receive_purchase_order(id):
    purchase_order = PurchaseOrder.query.get_or_404(id)

    if purchase_order.status != 'ordered':
        flash('只能接收已下单的订单。', 'danger')
        return redirect(url_for('inventory.purchase_orders'))

    inventory = Inventory.query.filter_by(
        item_id=purchase_order.item_id,
        warehouse='主仓库'
    ).first()

    if not inventory:
        inventory = Inventory(
            item_id=purchase_order.item_id,
            warehouse='主仓库',
            quantity=0,
            min_stock=0
        )
        db.session.add(inventory)

    inventory.quantity += purchase_order.quantity
    purchase_order.status = 'received'
    purchase_order.received_at = datetime.utcnow()
    purchase_order.received_by_id = current_user.id

    db.session.commit()
    flash('物资已入库。', 'success')
    return redirect(url_for('inventory.purchase_orders'))


@inventory.route('/requisitions')
@login_required
def requisitions():
    if current_user.is_manager():
        requisitions = Requisition.query.order_by(Requisition.created_at.desc()).all()
    else:
        requisitions = Requisition.query.filter_by(
            requester_id=current_user.id
        ).order_by(Requisition.created_at.desc()).all()
    return render_template(
        'inventory/requisitions.html',
        title='领用申请',
        requisitions=requisitions
    )


@inventory.route('/requisition/new', methods=['GET', 'POST'])
@login_required
def new_requisition():
    form = RequisitionForm()
    if form.validate_on_submit():
        item = Item.query.get_or_404(form.item_id.data)
        inventory = Inventory.query.filter_by(item_id=form.item_id.data).first()

        if not inventory or inventory.quantity < form.quantity.data:
            flash('库存不足，无法申请。', 'danger')
            return redirect(url_for('inventory.new_requisition'))

        budget_ok, is_over_budget, estimated_cost = check_budget_availability(
            current_user.department_id,
            form.item_id.data,
            form.quantity.data
        )

        expected_return_date = None
        if form.usage_days.data:
            expected_return_date = date.today()
            from datetime import timedelta
            expected_return_date += timedelta(days=form.usage_days.data)

        requisition = Requisition(
            item_id=form.item_id.data,
            requester_id=current_user.id,
            department_id=current_user.department_id,
            quantity=form.quantity.data,
            purpose=form.purpose.data,
            usage_days=form.usage_days.data,
            expected_return_date=expected_return_date,
            status='pending'
        )

        if is_over_budget:
            requisition.status = 'over_budget_pending'
            flash('领用金额超出部门预算，将提交多级审批。', 'warning')

        db.session.add(requisition)
        db.session.commit()
        flash('领用申请已提交。', 'success')

        approvers = User.query.filter(User.role.in_(['admin', 'manager', 'approver'])).all()
        for approver in approvers:
            create_notification(
                approver.id,
                '新领用申请待审批',
                f'有新的领用申请需要您审批，申请ID: {requisition.id}',
                'info',
                'requisition',
                requisition.id
            )

        return redirect(url_for('inventory.requisitions'))
    return render_template(
        'inventory/requisition_form.html',
        title='新建领用申请',
        form=form,
        edit_mode=False
    )


@inventory.route('/requisition/<int:id>')
@login_required
def view_requisition(id):
    requisition = Requisition.query.get_or_404(id)
    return render_template(
        'inventory/requisition_detail.html',
        title='领用申请详情',
        requisition=requisition
    )


@inventory.route('/requisition/<int:id>/approve', methods=['GET', 'POST'])
@login_required
def approve_requisition(id):
    if not current_user.is_approver():
        flash('您没有审批权限。', 'danger')
        return redirect(url_for('inventory.requisitions'))

    requisition = Requisition.query.get_or_404(id)
    form = ApprovalForm()

    if form.validate_on_submit():
        if form.decision.data == 'approve':
            requisition.status = 'approved'
            requisition.approved_by_id = current_user.id
            requisition.approved_at = datetime.utcnow()
            flash('领用申请已批准。', 'success')

            create_notification(
                requisition.requester_id,
                '领用申请已批准',
                f'您的领用申请 (ID: {requisition.id}) 已被批准。',
                'success',
                'requisition',
                requisition.id
            )
        else:
            requisition.status = 'rejected'
            requisition.rejection_reason = form.rejection_reason.data
            flash('领用申请已驳回。', 'warning')

            create_notification(
                requisition.requester_id,
                '领用申请被驳回',
                f'您的领用申请 (ID: {requisition.id}) 被驳回。原因: {form.rejection_reason.data}',
                'error',
                'requisition',
                requisition.id
            )

        db.session.commit()
        return redirect(url_for('inventory.view_requisition', id=id))

    return render_template(
        'inventory/requisition_approve.html',
        title='审批领用申请',
        form=form,
        requisition=requisition
    )


@inventory.route('/requisition/<int:id>/issue', methods=['POST'])
@login_required
def issue_requisition(id):
    if not current_user.is_manager():
        flash('您没有发放权限。', 'danger')
        return redirect(url_for('inventory.requisitions'))

    requisition = Requisition.query.get_or_404(id)

    if requisition.status != 'approved':
        flash('只能发放已批准的领用申请。', 'danger')
        return redirect(url_for('inventory.view_requisition', id=id))

    inventory = Inventory.query.filter_by(item_id=requisition.item_id).first()
    if not inventory or inventory.quantity < requisition.quantity:
        flash('库存不足，无法发放。', 'danger')
        return redirect(url_for('inventory.view_requisition', id=id))

    inventory.quantity -= requisition.quantity
    requisition.status = 'issued'
    requisition.issued_by_id = current_user.id
    requisition.issued_at = datetime.utcnow()

    item = Item.query.get(requisition.item_id)
    if item:
        current_year = datetime.utcnow().year
        budget = Budget.query.filter_by(
            department_id=requisition.department_id,
            year=current_year
        ).first()
        if budget:
            budget.used_amount += item.unit_price * requisition.quantity

    db.session.commit()
    flash('物资已发放。', 'success')

    create_notification(
        requisition.requester_id,
        '物资已发放',
        f'您申请的物资 (ID: {requisition.id}) 已发放。',
        'success',
        'requisition',
        requisition.id
    )

    return redirect(url_for('inventory.view_requisition', id=id))


@inventory.route('/return/new/<int:requisition_id>', methods=['GET', 'POST'])
@login_required
def new_return(requisition_id):
    requisition = Requisition.query.get_or_404(requisition_id)
    form = ReturnForm()

    if form.validate_on_submit():
        if form.quantity.data > requisition.quantity:
            flash('归还数量不能超过领用数量。', 'danger')
            return redirect(url_for('inventory.new_return', requisition_id=requisition_id))

        return_item = Return(
            requisition_id=requisition_id,
            item_id=requisition.item_id,
            returner_id=current_user.id,
            quantity=form.quantity.data,
            condition=form.condition.data,
            notes=form.notes.data
        )
        db.session.add(return_item)

        if form.condition.data == 'good':
            inventory = Inventory.query.filter_by(item_id=requisition.item_id).first()
            if inventory:
                inventory.quantity += form.quantity.data

        requisition.status = 'returned'
        requisition.actual_return_date = date.today()

        db.session.commit()
        flash('归还登记已提交。', 'success')
        return redirect(url_for('inventory.requisitions'))

    return render_template(
        'inventory/return_form.html',
        title='归还登记',
        form=form,
        requisition=requisition
    )


@inventory.route('/transfers')
@login_required
def transfers():
    transfers = Transfer.query.order_by(Transfer.created_at.desc()).all()
    return render_template(
        'inventory/transfers.html',
        title='调拨管理',
        transfers=transfers
    )


@inventory.route('/transfer/new', methods=['GET', 'POST'])
@login_required
def new_transfer():
    form = TransferForm()
    if form.validate_on_submit():
        inventory = Inventory.query.filter_by(item_id=form.item_id.data).first()
        if not inventory or inventory.quantity < form.quantity.data:
            flash('库存不足，无法调拨。', 'danger')
            return redirect(url_for('inventory.new_transfer'))

        transfer = Transfer(
            item_id=form.item_id.data,
            from_department_id=current_user.department_id,
            to_department_id=form.to_department_id.data,
            quantity=form.quantity.data,
            reason=form.reason.data,
            status='pending',
            requested_by_id=current_user.id
        )
        db.session.add(transfer)
        db.session.commit()
        flash('调拨申请已提交。', 'success')

        approvers = User.query.filter(User.role.in_(['admin', 'manager'])).all()
        for approver in approvers:
            create_notification(
                approver.id,
                '新调拨申请待审批',
                f'有新的调拨申请需要您审批，申请ID: {transfer.id}',
                'info',
                'transfer',
                transfer.id
            )

        return redirect(url_for('inventory.transfers'))
    return render_template(
        'inventory/transfer_form.html',
        title='新建调拨申请',
        form=form,
        edit_mode=False
    )


@inventory.route('/transfer/<int:id>/approve', methods=['GET', 'POST'])
@login_required
def approve_transfer(id):
    if not current_user.is_manager():
        flash('您没有审批权限。', 'danger')
        return redirect(url_for('inventory.transfers'))

    transfer = Transfer.query.get_or_404(id)
    form = ApprovalForm()

    if form.validate_on_submit():
        if form.decision.data == 'approve':
            transfer.status = 'approved'
            transfer.approved_by_id = current_user.id
            transfer.approved_at = datetime.utcnow()

            inventory = Inventory.query.filter_by(item_id=transfer.item_id).first()
            if inventory:
                inventory.quantity -= transfer.quantity

            transfer.status = 'transferred'
            transfer.transferred_at = datetime.utcnow()

            flash('调拨申请已批准并完成调拨。', 'success')

            create_notification(
                transfer.requested_by_id,
                '调拨申请已批准',
                f'您的调拨申请 (ID: {transfer.id}) 已被批准。',
                'success',
                'transfer',
                transfer.id
            )
        else:
            transfer.status = 'rejected'
            transfer.rejection_reason = form.rejection_reason.data
            flash('调拨申请已驳回。', 'warning')

            create_notification(
                transfer.requested_by_id,
                '调拨申请被驳回',
                f'您的调拨申请 (ID: {transfer.id}) 被驳回。原因: {form.rejection_reason.data}',
                'error',
                'transfer',
                transfer.id
            )

        db.session.commit()
        return redirect(url_for('inventory.transfers'))

    return render_template(
        'inventory/transfer_approve.html',
        title='审批调拨申请',
        form=form,
        transfer=transfer
    )


@inventory.route('/write_offs')
@login_required
def write_offs():
    write_offs = WriteOff.query.order_by(WriteOff.created_at.desc()).all()
    return render_template(
        'inventory/write_offs.html',
        title='损耗核销',
        write_offs=write_offs
    )


@inventory.route('/write_off/new', methods=['GET', 'POST'])
@login_required
def new_write_off():
    form = WriteOffForm()
    if form.validate_on_submit():
        inventory = Inventory.query.filter_by(item_id=form.item_id.data).first()
        if not inventory or inventory.quantity < form.quantity.data:
            flash('库存不足，无法核销。', 'danger')
            return redirect(url_for('inventory.new_write_off'))

        write_off = WriteOff(
            item_id=form.item_id.data,
            quantity=form.quantity.data,
            reason=form.reason.data,
            loss_type=form.loss_type.data,
            status='pending',
            requested_by_id=current_user.id
        )
        db.session.add(write_off)
        db.session.commit()
        flash('核销申请已提交。', 'success')

        approvers = User.query.filter(User.role.in_(['admin', 'manager'])).all()
        for approver in approvers:
            create_notification(
                approver.id,
                '新核销申请待审批',
                f'有新的核销申请需要您审批，申请ID: {write_off.id}',
                'info',
                'write_off',
                write_off.id
            )

        return redirect(url_for('inventory.write_offs'))
    return render_template(
        'inventory/write_off_form.html',
        title='新建核销申请',
        form=form,
        edit_mode=False
    )


@inventory.route('/write_off/<int:id>/approve', methods=['GET', 'POST'])
@login_required
def approve_write_off(id):
    if not current_user.is_manager():
        flash('您没有审批权限。', 'danger')
        return redirect(url_for('inventory.write_offs'))

    write_off = WriteOff.query.get_or_404(id)
    form = ApprovalForm()

    if form.validate_on_submit():
        if form.decision.data == 'approve':
            write_off.status = 'approved'
            write_off.approved_by_id = current_user.id
            write_off.approved_at = datetime.utcnow()

            inventory = Inventory.query.filter_by(item_id=write_off.item_id).first()
            if inventory:
                inventory.quantity -= write_off.quantity

            write_off.status = 'written_off'
            write_off.written_off_at = datetime.utcnow()

            flash('核销申请已批准并完成核销。', 'success')

            create_notification(
                write_off.requested_by_id,
                '核销申请已批准',
                f'您的核销申请 (ID: {write_off.id}) 已被批准。',
                'success',
                'write_off',
                write_off.id
            )
        else:
            write_off.status = 'rejected'
            write_off.rejection_reason = form.rejection_reason.data
            flash('核销申请已驳回。', 'warning')

            create_notification(
                write_off.requested_by_id,
                '核销申请被驳回',
                f'您的核销申请 (ID: {write_off.id}) 被驳回。原因: {form.rejection_reason.data}',
                'error',
                'write_off',
                write_off.id
            )

        db.session.commit()
        return redirect(url_for('inventory.write_offs'))

    return render_template(
        'inventory/write_off_approve.html',
        title='审批核销申请',
        form=form,
        write_off=write_off
    )
