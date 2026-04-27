from datetime import datetime
from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.routes import notification
from app.models import Notification, User


@notification.route('/notifications')
@login_required
def notifications():
    notifications = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).all()

    unread_count = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()

    return render_template(
        'notification/notifications.html',
        title='消息中心',
        notifications=notifications,
        unread_count=unread_count
    )


@notification.route('/notification/<int:id>')
@login_required
def view_notification(id):
    notification = Notification.query.get_or_404(id)

    if notification.user_id != current_user.id and not current_user.is_admin():
        flash('您没有权限查看此消息。', 'danger')
        return redirect(url_for('notification.notifications'))

    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.utcnow()
        db.session.commit()

    return render_template(
        'notification/notification_detail.html',
        title='消息详情',
        notification=notification
    )


@notification.route('/notification/<int:id>/mark_read', methods=['POST'])
@login_required
def mark_read(id):
    notification = Notification.query.get_or_404(id)

    if notification.user_id != current_user.id:
        flash('您没有权限操作此消息。', 'danger')
        return redirect(url_for('notification.notifications'))

    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.session.commit()
    flash('消息已标记为已读。', 'success')
    return redirect(url_for('notification.notifications'))


@notification.route('/notification/<int:id>/mark_unread', methods=['POST'])
@login_required
def mark_unread(id):
    notification = Notification.query.get_or_404(id)

    if notification.user_id != current_user.id:
        flash('您没有权限操作此消息。', 'danger')
        return redirect(url_for('notification.notifications'))

    notification.is_read = False
    notification.read_at = None
    db.session.commit()
    flash('消息已标记为未读。', 'success')
    return redirect(url_for('notification.notifications'))


@notification.route('/notifications/mark_all_read', methods=['POST'])
@login_required
def mark_all_read():
    Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).update({
        'is_read': True,
        'read_at': datetime.utcnow()
    })
    db.session.commit()
    flash('所有消息已标记为已读。', 'success')
    return redirect(url_for('notification.notifications'))


@notification.route('/api/notifications/unread')
@login_required
def api_unread_notifications():
    notifications = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).order_by(Notification.created_at.desc()).all()

    result = []
    for n in notifications:
        result.append({
            'id': n.id,
            'title': n.title,
            'message': n.message,
            'type': n.notification_type,
            'created_at': n.created_at.strftime('%Y-%m-%d %H:%M:%S') if n.created_at else None
        })

    return jsonify({
        'success': True,
        'count': len(result),
        'notifications': result
    })


@notification.route('/api/notifications/<int:id>/read', methods=['POST'])
@login_required
def api_mark_read(id):
    notification = Notification.query.get_or_404(id)

    if notification.user_id != current_user.id:
        return jsonify({
            'success': False,
            'message': '您没有权限操作此消息。'
        }), 403

    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.session.commit()

    return jsonify({
        'success': True,
        'message': '消息已标记为已读。'
    })


def check_inventory_alerts():
    from app.models import Inventory, Item, User
    low_stock_items = Inventory.query.filter(Inventory.quantity <= Inventory.min_stock).all()

    for inventory in low_stock_items:
        item = Item.query.get(inventory.item_id)
        if item:
            managers = User.query.filter(User.role.in_(['admin', 'manager'])).all()
            for manager in managers:
                existing = Notification.query.filter_by(
                    user_id=manager.id,
                    related_type='inventory_alert',
                    related_id=inventory.id,
                    is_read=False
                ).first()

                if not existing:
                    notification = Notification(
                        user_id=manager.id,
                        title='库存预警',
                        message=f'物资 {item.name} (代码: {item.code}) 库存不足。当前库存: {inventory.quantity}, 最小库存: {inventory.min_stock}',
                        notification_type='warning',
                        related_type='inventory_alert',
                        related_id=inventory.id
                    )
                    db.session.add(notification)

    db.session.commit()


def check_requisition_duedate_alerts():
    from datetime import date
    from app.models import Requisition, User
    today = date.today()
    upcoming_dues = Requisition.query.filter(
        Requisition.status == 'issued',
        Requisition.expected_return_date >= today
    ).all()

    for req in upcoming_dues:
        days_until = (req.expected_return_date - today).days
        if days_until <= 3:
            user = User.query.get(req.requester_id)
            if user:
                existing = Notification.query.filter_by(
                    user_id=req.requester_id,
                    related_type='requisition_duedate',
                    related_id=req.id,
                    is_read=False
                ).first()

                if not existing:
                    notification = Notification(
                        user_id=req.requester_id,
                        title='领用即将到期',
                        message=f'您的领用申请 (ID: {req.id}) 将于 {days_until} 天后到期，请及时归还。',
                        notification_type='warning',
                        related_type='requisition_duedate',
                        related_id=req.id
                    )
                    db.session.add(notification)

    db.session.commit()


def check_overdue_requisitions():
    from datetime import date
    from app.models import Requisition, User
    today = date.today()
    overdue = Requisition.query.filter(
        Requisition.status == 'issued',
        Requisition.expected_return_date < today
    ).all()

    for req in overdue:
        user = User.query.get(req.requester_id)
        if user:
            existing = Notification.query.filter_by(
                user_id=req.requester_id,
                related_type='requisition_overdue',
                related_id=req.id,
                is_read=False
            ).first()

            if not existing:
                notification = Notification(
                    user_id=req.requester_id,
                    title='领用已逾期',
                    message=f'您的领用申请 (ID: {req.id}) 已逾期，请立即归还。',
                    notification_type='error',
                    related_type='requisition_overdue',
                    related_id=req.id
                )
                db.session.add(notification)

    db.session.commit()
