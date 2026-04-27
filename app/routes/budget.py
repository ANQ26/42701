from datetime import datetime
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.routes import budget
from app.forms import BudgetForm
from app.models import Budget, Department, Requisition, Item


@budget.route('/budgets')
@login_required
def budgets():
    if current_user.is_manager():
        budgets = Budget.query.order_by(Budget.year.desc(), Budget.department_id).all()
    else:
        budgets = Budget.query.filter_by(
            department_id=current_user.department_id
        ).order_by(Budget.year.desc()).all()

    current_year = datetime.utcnow().year
    current_budgets = [b for b in budgets if b.year == current_year]

    return render_template(
        'budget/budgets.html',
        title='预算管理',
        budgets=budgets,
        current_budgets=current_budgets,
        current_year=current_year
    )


@budget.route('/budget/new', methods=['GET', 'POST'])
@login_required
def new_budget():
    if not current_user.is_manager():
        flash('您没有创建预算的权限。', 'danger')
        return redirect(url_for('budget.budgets'))

    form = BudgetForm()
    if form.validate_on_submit():
        existing_budget = Budget.query.filter_by(
            department_id=form.department_id.data,
            year=form.year.data
        ).first()

        if existing_budget:
            flash('该部门该年度的预算已存在。', 'danger')
            return redirect(url_for('budget.new_budget'))

        budget = Budget(
            department_id=form.department_id.data,
            year=form.year.data,
            amount=form.amount.data,
            used_amount=0.0
        )
        db.session.add(budget)
        db.session.commit()
        flash('预算已创建。', 'success')
        return redirect(url_for('budget.budgets'))

    return render_template(
        'budget/budget_form.html',
        title='新建预算',
        form=form,
        edit_mode=False
    )


@budget.route('/budget/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_budget(id):
    if not current_user.is_manager():
        flash('您没有编辑预算的权限。', 'danger')
        return redirect(url_for('budget.budgets'))

    budget = Budget.query.get_or_404(id)
    form = BudgetForm()

    if form.validate_on_submit():
        budget.amount = form.amount.data
        db.session.commit()
        flash('预算已更新。', 'success')
        return redirect(url_for('budget.budgets'))

    elif request.method == 'GET':
        form.department_id.data = budget.department_id
        form.year.data = budget.year
        form.amount.data = budget.amount

    return render_template(
        'budget/budget_form.html',
        title='编辑预算',
        form=form,
        edit_mode=True,
        budget=budget
    )


@budget.route('/budget/<int:id>')
@login_required
def view_budget(id):
    budget = Budget.query.get_or_404(id)

    if not current_user.is_manager() and budget.department_id != current_user.department_id:
        flash('您没有权限查看此预算。', 'danger')
        return redirect(url_for('budget.budgets'))

    requisitions = Requisition.query.filter_by(
        department_id=budget.department_id,
        status='issued'
    ).all()

    budget_requisitions = []
    for req in requisitions:
        if req.issued_at and req.issued_at.year == budget.year:
            item = Item.query.get(req.item_id)
            if item:
                budget_requisitions.append({
                    'id': req.id,
                    'item_name': item.name,
                    'quantity': req.quantity,
                    'unit_price': item.unit_price,
                    'total_price': item.unit_price * req.quantity,
                    'issued_at': req.issued_at
                })

    return render_template(
        'budget/budget_detail.html',
        title='预算详情',
        budget=budget,
        requisitions=budget_requisitions
    )


@budget.route('/budget/warnings')
@login_required
def budget_warnings():
    if not current_user.is_manager():
        flash('您没有权限查看预算预警。', 'danger')
        return redirect(url_for('budget.budgets'))

    current_year = datetime.utcnow().year
    budgets = Budget.query.filter_by(year=current_year).all()

    warnings = []
    for budget in budgets:
        usage_percentage = budget.get_usage_percentage()
        if usage_percentage >= 80:
            warnings.append({
                'budget': budget,
                'usage_percentage': usage_percentage,
                'warning_level': 'danger' if usage_percentage >= 100 else 'warning'
            })

    return render_template(
        'budget/budget_warnings.html',
        title='预算预警',
        warnings=warnings
    )
