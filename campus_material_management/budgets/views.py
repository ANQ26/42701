from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError, PermissionDenied
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from .models import DepartmentBudget, BudgetTransaction, BudgetWarning
from .services import BudgetQueryService, BudgetService
from departments.models import Department
from materials.models import MaterialCategory


class BudgetListView(LoginRequiredMixin, APIView):
    """
    预算列表视图
    支持分页、筛选、搜索
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """
        获取预算列表
        查询参数：
        - department_id: 部门ID
        - year: 年度
        - usage_status: 使用状态 (normal/warning/over)
        - min_usage_percentage: 最低使用率百分比
        - max_usage_percentage: 最高使用率百分比
        - page: 页码 (默认 1)
        - page_size: 每页数量 (默认 20)
        """
        user = request.user
        
        department_id = request.query_params.get('department_id')
        if department_id:
            try:
                department_id = int(department_id)
            except (ValueError, TypeError):
                return Response(
                    {'error': 'department_id 必须是整数'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        if not user.is_admin():
            if department_id and user.department and department_id != user.department.id:
                return Response(
                    {'error': '您没有权限查看其他部门的预算'},
                    status=status.HTTP_403_FORBIDDEN
                )
            if not department_id and user.department:
                department_id = user.department.id
        
        year = request.query_params.get('year')
        if year:
            try:
                year = int(year)
            except (ValueError, TypeError):
                return Response(
                    {'error': 'year 必须是整数'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        usage_status = request.query_params.get('usage_status')
        if usage_status and usage_status not in ['normal', 'warning', 'over']:
            return Response(
                {'error': 'usage_status 必须是 normal, warning 或 over'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        min_usage_percentage = request.query_params.get('min_usage_percentage')
        if min_usage_percentage:
            try:
                min_usage_percentage = float(min_usage_percentage)
            except (ValueError, TypeError):
                return Response(
                    {'error': 'min_usage_percentage 必须是数字'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        max_usage_percentage = request.query_params.get('max_usage_percentage')
        if max_usage_percentage:
            try:
                max_usage_percentage = float(max_usage_percentage)
            except (ValueError, TypeError):
                return Response(
                    {'error': 'max_usage_percentage 必须是数字'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        page = request.query_params.get('page', 1)
        try:
            page = int(page)
            if page < 1:
                page = 1
        except (ValueError, TypeError):
            page = 1
        
        page_size = request.query_params.get('page_size', 20)
        try:
            page_size = int(page_size)
            if page_size < 1:
                page_size = 20
            if page_size > 100:
                page_size = 100
        except (ValueError, TypeError):
            page_size = 20
        
        result = BudgetQueryService.get_budgets_with_filters(
            department_id=department_id,
            year=year,
            usage_status=usage_status,
            min_usage_percentage=min_usage_percentage,
            max_usage_percentage=max_usage_percentage,
            page=page,
            page_size=page_size
        )
        
        return Response(result)


class BudgetDetailView(LoginRequiredMixin, APIView):
    """
    预算详情视图
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, pk):
        """
        获取预算详情
        """
        user = request.user
        
        try:
            budget = DepartmentBudget.objects.select_related(
                'department', 'category', 'created_by', 'approved_by'
            ).get(pk=pk)
        except DepartmentBudget.DoesNotExist:
            return Response(
                {'error': '预算不存在'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        if not user.is_admin() and user.department != budget.department:
            return Response(
                {'error': '您没有权限查看此预算'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        data = {
            'id': budget.id,
            'department': {
                'id': budget.department.id,
                'name': budget.department.name,
                'code': budget.department.code,
                'type': budget.department.get_type_display(),
            } if budget.department else None,
            'category': {
                'id': budget.category.id,
                'name': budget.category.name,
                'type': budget.category.get_type_display(),
            } if budget.category else None,
            'year': budget.year,
            'total_amount': float(budget.total_amount),
            'used_amount': float(budget.used_amount),
            'reserved_amount': float(budget.reserved_amount),
            'available_amount': float(budget.get_available_amount()),
            'usage_percentage': round(budget.get_usage_percentage(), 2),
            'warning_threshold': float(budget.warning_threshold),
            'is_warning': budget.is_warning(),
            'is_over_budget': budget.is_over_budget(),
            'description': budget.description,
            'status': budget.get_status_display(),
            'status_code': budget.status,
            'created_by': {
                'id': budget.created_by.id,
                'name': budget.created_by.get_full_name(),
            } if budget.created_by else None,
            'approved_by': {
                'id': budget.approved_by.id,
                'name': budget.approved_by.get_full_name(),
            } if budget.approved_by else None,
            'approved_at': budget.approved_at,
            'created_at': budget.created_at,
            'updated_at': budget.updated_at,
        }
        
        return Response(data)
    
    @transaction.atomic
    def put(self, request, pk):
        """
        更新预算
        校验：新预算金额 >= 已使用金额
        """
        user = request.user
        
        try:
            budget = DepartmentBudget.objects.select_for_update().select_related(
                'department'
            ).get(pk=pk)
        except DepartmentBudget.DoesNotExist:
            return Response(
                {'error': '预算不存在'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        if not user.is_admin():
            return Response(
                {'error': '只有管理员可以修改预算'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        data = request.data
        
        new_total_amount = data.get('total_amount')
        if new_total_amount is not None:
            try:
                new_total_amount = float(new_total_amount)
            except (ValueError, TypeError):
                return Response(
                    {'error': 'total_amount 必须是数字'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if new_total_amount < 0:
                return Response(
                    {'error': '预算金额不能为负数'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if new_total_amount < float(budget.used_amount):
                return Response(
                    {'error': f'新预算金额（¥{new_total_amount}）不能小于已使用金额（¥{budget.used_amount}）'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            remark = data.get('remark', '预算调整')
            try:
                BudgetService.adjust_budget(
                    budget=budget,
                    new_total_amount=new_total_amount,
                    operator=user,
                    remark=remark
                )
            except ValidationError as e:
                return Response(
                    {'error': str(e)},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        description = data.get('description')
        if description is not None:
            budget.description = description
        
        warning_threshold = data.get('warning_threshold')
        if warning_threshold is not None:
            try:
                warning_threshold = float(warning_threshold)
                if warning_threshold < 0 or warning_threshold > 100:
                    return Response(
                        {'error': 'warning_threshold 必须在 0-100 之间'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                budget.warning_threshold = warning_threshold
            except (ValueError, TypeError):
                return Response(
                    {'error': 'warning_threshold 必须是数字'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        budget.save()
        
        return Response({
            'message': '预算更新成功',
            'budget': {
                'id': budget.id,
                'total_amount': float(budget.total_amount),
                'used_amount': float(budget.used_amount),
                'available_amount': float(budget.get_available_amount()),
            }
        })


class BudgetCreateView(LoginRequiredMixin, APIView):
    """
    预算创建视图
    """
    permission_classes = [IsAuthenticated]
    
    @transaction.atomic
    def post(self, request):
        """
        创建新预算
        """
        user = request.user
        
        if not user.is_admin():
            return Response(
                {'error': '只有管理员可以创建预算'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        data = request.data
        
        department_id = data.get('department_id')
        if not department_id:
            return Response(
                {'error': '请指定部门'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            department = Department.objects.get(pk=department_id)
        except Department.DoesNotExist:
            return Response(
                {'error': '部门不存在'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        year = data.get('year')
        if not year:
            return Response(
                {'error': '请指定年度'},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            year = int(year)
        except (ValueError, TypeError):
            return Response(
                {'error': 'year 必须是整数'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        total_amount = data.get('total_amount')
        if total_amount is None:
            return Response(
                {'error': '请指定预算金额'},
                status=status.HTTP_400_BAD_REQUEST
            )
        try:
            total_amount = float(total_amount)
            if total_amount < 0:
                return Response(
                    {'error': '预算金额不能为负数'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except (ValueError, TypeError):
            return Response(
                {'error': 'total_amount 必须是数字'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        category_id = data.get('category_id')
        category = None
        if category_id:
            try:
                category = MaterialCategory.objects.get(pk=category_id)
            except MaterialCategory.DoesNotExist:
                return Response(
                    {'error': '物资分类不存在'},
                    status=status.HTTP_404_NOT_FOUND
                )
        
        existing = DepartmentBudget.objects.filter(
            department=department,
            category=category,
            year=year
        ).first()
        
        if existing:
            return Response(
                {'error': '该部门该年度该分类的预算已存在'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        warning_threshold = data.get('warning_threshold', 80.0)
        try:
            warning_threshold = float(warning_threshold)
            if warning_threshold < 0 or warning_threshold > 100:
                warning_threshold = 80.0
        except (ValueError, TypeError):
            warning_threshold = 80.0
        
        budget = DepartmentBudget.objects.create(
            department=department,
            category=category,
            year=year,
            total_amount=total_amount,
            used_amount=0,
            reserved_amount=0,
            warning_threshold=warning_threshold,
            description=data.get('description', ''),
            status='DRAFT',
            created_by=user,
        )
        
        return Response({
            'message': '预算创建成功',
            'budget': {
                'id': budget.id,
                'department': budget.department.name,
                'year': budget.year,
                'total_amount': float(budget.total_amount),
            }
        }, status=status.HTTP_201_CREATED)


class BudgetWarningListView(LoginRequiredMixin, APIView):
    """
    预算预警列表视图
    支持分页、筛选
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """
        获取预算预警列表
        查询参数：
        - budget_id: 预算ID
        - department_id: 部门ID
        - year: 年度
        - level: 预警级别 (INFO/WARNING/DANGER)
        - is_resolved: 是否已处理 (true/false)
        - page: 页码 (默认 1)
        - page_size: 每页数量 (默认 20)
        """
        user = request.user
        
        department_id = request.query_params.get('department_id')
        if department_id:
            try:
                department_id = int(department_id)
            except (ValueError, TypeError):
                return Response(
                    {'error': 'department_id 必须是整数'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        if not user.is_admin():
            if department_id and user.department and department_id != user.department.id:
                return Response(
                    {'error': '您没有权限查看其他部门的预算预警'},
                    status=status.HTTP_403_FORBIDDEN
                )
            if not department_id and user.department:
                department_id = user.department.id
        
        budget_id = request.query_params.get('budget_id')
        if budget_id:
            try:
                budget_id = int(budget_id)
            except (ValueError, TypeError):
                return Response(
                    {'error': 'budget_id 必须是整数'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        year = request.query_params.get('year')
        if year:
            try:
                year = int(year)
            except (ValueError, TypeError):
                return Response(
                    {'error': 'year 必须是整数'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        level = request.query_params.get('level')
        if level and level not in ['INFO', 'WARNING', 'DANGER']:
            return Response(
                {'error': 'level 必须是 INFO, WARNING 或 DANGER'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        is_resolved = request.query_params.get('is_resolved')
        if is_resolved is not None:
            is_resolved = is_resolved.lower() == 'true'
        
        page = request.query_params.get('page', 1)
        try:
            page = int(page)
            if page < 1:
                page = 1
        except (ValueError, TypeError):
            page = 1
        
        page_size = request.query_params.get('page_size', 20)
        try:
            page_size = int(page_size)
            if page_size < 1:
                page_size = 20
            if page_size > 100:
                page_size = 100
        except (ValueError, TypeError):
            page_size = 20
        
        result = BudgetQueryService.get_budget_warnings_with_filters(
            budget_id=budget_id,
            department_id=department_id,
            year=year,
            level=level,
            is_resolved=is_resolved,
            page=page,
            page_size=page_size
        )
        
        return Response(result)


class BudgetWarningResolveView(LoginRequiredMixin, APIView):
    """
    预算预警处理视图
    """
    permission_classes = [IsAuthenticated]
    
    @transaction.atomic
    def post(self, request, pk):
        """
        标记预警为已处理
        """
        user = request.user
        
        try:
            warning = BudgetWarning.objects.select_related(
                'budget', 'budget__department'
            ).get(pk=pk)
        except BudgetWarning.DoesNotExist:
            return Response(
                {'error': '预警不存在'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        if not user.is_admin() and user.department != warning.budget.department:
            return Response(
                {'error': '您没有权限处理此预警'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if warning.is_resolved:
            return Response(
                {'error': '此预警已处理'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        resolved_remark = request.data.get('resolved_remark', '')
        
        warning.is_resolved = True
        warning.resolved_by = user
        warning.resolved_at = timezone.now()
        warning.resolved_remark = resolved_remark
        warning.save()
        
        return Response({
            'message': '预警已处理',
            'warning': {
                'id': warning.id,
                'is_resolved': True,
                'resolved_at': warning.resolved_at,
            }
        })


class BudgetTransactionListView(LoginRequiredMixin, APIView):
    """
    预算变动记录视图
    支持分页、筛选
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, pk=None):
        """
        获取预算变动记录
        查询参数：
        - budget_id: 预算ID (或通过 URL pk 参数)
        - transaction_type: 变动类型
        - start_date: 开始日期
        - end_date: 结束日期
        - page: 页码 (默认 1)
        - page_size: 每页数量 (默认 20)
        """
        user = request.user
        
        budget_id = pk or request.query_params.get('budget_id')
        if budget_id:
            try:
                budget_id = int(budget_id)
            except (ValueError, TypeError):
                return Response(
                    {'error': 'budget_id 必须是整数'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        if not user.is_admin():
            if budget_id:
                try:
                    budget = DepartmentBudget.objects.select_related('department').get(pk=budget_id)
                    if user.department != budget.department:
                        return Response(
                            {'error': '您没有权限查看此预算的变动记录'},
                            status=status.HTTP_403_FORBIDDEN
                        )
                except DepartmentBudget.DoesNotExist:
                    return Response(
                        {'error': '预算不存在'},
                        status=status.HTTP_404_NOT_FOUND
                    )
        
        transaction_type = request.query_params.get('transaction_type')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        page = request.query_params.get('page', 1)
        try:
            page = int(page)
            if page < 1:
                page = 1
        except (ValueError, TypeError):
            page = 1
        
        page_size = request.query_params.get('page_size', 20)
        try:
            page_size = int(page_size)
            if page_size < 1:
                page_size = 20
            if page_size > 100:
                page_size = 100
        except (ValueError, TypeError):
            page_size = 20
        
        result = BudgetQueryService.get_budget_transactions(
            budget_id=budget_id,
            transaction_type=transaction_type,
            start_date=start_date,
            end_date=end_date,
            page=page,
            page_size=page_size
        )
        
        return Response(result)


class BudgetSummaryView(LoginRequiredMixin, APIView):
    """
    预算汇总视图
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """
        获取预算汇总信息
        """
        user = request.user
        
        query = DepartmentBudget.objects.select_related('department', 'category')
        
        if not user.is_admin():
            if user.department:
                query = query.filter(department=user.department)
            else:
                query = query.none()
        
        department_id = request.query_params.get('department_id')
        if department_id:
            try:
                department_id = int(department_id)
                if not user.is_admin() and user.department and department_id != user.department.id:
                    return Response(
                        {'error': '您没有权限查看其他部门的预算汇总'},
                        status=status.HTTP_403_FORBIDDEN
                    )
                query = query.filter(department_id=department_id)
            except (ValueError, TypeError):
                pass
        
        year = request.query_params.get('year')
        if year:
            try:
                year = int(year)
                query = query.filter(year=year)
            except (ValueError, TypeError):
                pass
        
        budgets = list(query.all())
        
        total_budget = sum(float(b.total_amount) for b in budgets)
        total_used = sum(float(b.used_amount) for b in budgets)
        total_reserved = sum(float(b.reserved_amount) for b in budgets)
        total_available = total_budget - total_used - total_reserved
        
        avg_usage_percentage = 0
        if budgets:
            avg_usage_percentage = sum(b.get_usage_percentage() for b in budgets) / len(budgets)
        
        warning_count = sum(1 for b in budgets if b.is_warning())
        over_budget_count = sum(1 for b in budgets if b.is_over_budget())
        
        department_summaries = {}
        for budget in budgets:
            dept_id = budget.department.id if budget.department else None
            if dept_id not in department_summaries:
                department_summaries[dept_id] = {
                    'department_id': dept_id,
                    'department_name': budget.department.name if budget.department else '未分配',
                    'total_budget': 0,
                    'total_used': 0,
                    'total_reserved': 0,
                    'budget_count': 0,
                }
            department_summaries[dept_id]['total_budget'] += float(budget.total_amount)
            department_summaries[dept_id]['total_used'] += float(budget.used_amount)
            department_summaries[dept_id]['total_reserved'] += float(budget.reserved_amount)
            department_summaries[dept_id]['budget_count'] += 1
        
        for summary in department_summaries.values():
            summary['total_available'] = summary['total_budget'] - summary['total_used'] - summary['total_reserved']
            if summary['total_budget'] > 0:
                summary['usage_percentage'] = round((summary['total_used'] / summary['total_budget']) * 100, 2)
            else:
                summary['usage_percentage'] = 0
        
        return Response({
            'summary': {
                'total_budget': total_budget,
                'total_used': total_used,
                'total_reserved': total_reserved,
                'total_available': total_available,
                'avg_usage_percentage': round(avg_usage_percentage, 2),
                'budget_count': len(budgets),
                'warning_count': warning_count,
                'over_budget_count': over_budget_count,
            },
            'department_summaries': list(department_summaries.values()),
        })
