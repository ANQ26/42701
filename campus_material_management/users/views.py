from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import CustomUser
from departments.models import Department


User = get_user_model()


class IsAdminOrSelf(permissions.BasePermission):
    """
    自定义权限：管理员或用户本人
    """
    def has_object_permission(self, request, view, obj):
        if request.user.is_admin():
            return True
        return obj == request.user


class UserProfileView(LoginRequiredMixin, APIView):
    """
    用户个人资料视图
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        user = request.user
        data = {
            'id': user.id,
            'username': user.username,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'full_name': user.get_full_name(),
            'email': user.email,
            'phone': user.phone,
            'gender': user.get_gender_display(),
            'employee_id': user.employee_id,
            'position': user.position,
            'role': user.get_role_display(),
            'role_code': user.role,
            'department': {
                'id': user.department.id if user.department else None,
                'name': user.department.name if user.department else None,
                'code': user.department.code if user.department else None,
            } if user.department else None,
            'is_active': user.is_active,
            'is_staff': user.is_staff,
            'is_superuser': user.is_superuser,
            'date_joined': user.date_joined,
            'last_login': user.last_login,
        }
        return Response(data)
    
    def put(self, request):
        user = request.user
        data = request.data
        
        allowed_fields = ['first_name', 'last_name', 'email', 'phone', 'position']
        for field in allowed_fields:
            if field in data:
                setattr(user, field, data[field])
        
        user.save()
        return Response({
            'message': '资料更新成功',
            'user': {
                'id': user.id,
                'username': user.username,
                'full_name': user.get_full_name(),
            }
        })


class CurrentUserView(LoginRequiredMixin, APIView):
    """
    当前用户信息视图
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        user = request.user
        from notifications.services import MessageService, TodoService
        
        data = {
            'id': user.id,
            'username': user.username,
            'full_name': user.get_full_name(),
            'email': user.email,
            'role': user.get_role_display(),
            'role_code': user.role,
            'department': {
                'id': user.department.id if user.department else None,
                'name': user.department.name if user.department else None,
            } if user.department else None,
            'notifications': {
                'unread_count': MessageService.get_unread_count(user),
                'pending_todos': TodoService.get_pending_todos(user).count(),
            }
        }
        return Response(data)


class UserListView(LoginRequiredMixin, APIView):
    """
    用户列表视图
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        if not request.user.is_admin():
            return Response(
                {'error': '您没有权限查看用户列表'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        users = CustomUser.objects.all()
        
        department_id = request.query_params.get('department')
        if department_id:
            users = users.filter(department_id=department_id)
        
        role = request.query_params.get('role')
        if role:
            users = users.filter(role=role)
        
        is_active = request.query_params.get('is_active')
        if is_active is not None:
            users = users.filter(is_active=is_active.lower() == 'true')
        
        search = request.query_params.get('search')
        if search:
            users = users.filter(
                models.Q(username__icontains=search) |
                models.Q(first_name__icontains=search) |
                models.Q(last_name__icontains=search) |
                models.Q(email__icontains=search) |
                models.Q(employee_id__icontains=search)
            )
        
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        start = (page - 1) * page_size
        end = page * page_size
        
        total = users.count()
        users_page = users[start:end]
        
        data = {
            'total': total,
            'page': page,
            'page_size': page_size,
            'results': [
                {
                    'id': user.id,
                    'username': user.username,
                    'full_name': user.get_full_name(),
                    'email': user.email,
                    'phone': user.phone,
                    'employee_id': user.employee_id,
                    'position': user.position,
                    'role': user.get_role_display(),
                    'role_code': user.role,
                    'department': {
                        'id': user.department.id if user.department else None,
                        'name': user.department.name if user.department else None,
                    } if user.department else None,
                    'is_active': user.is_active,
                    'date_joined': user.date_joined,
                }
                for user in users_page
            ]
        }
        return Response(data)


class UserDetailView(LoginRequiredMixin, APIView):
    """
    用户详情视图
    """
    permission_classes = [permissions.IsAuthenticated, IsAdminOrSelf]
    
    def get(self, request, pk):
        user = get_object_or_404(CustomUser, pk=pk)
        self.check_object_permissions(request, user)
        
        data = {
            'id': user.id,
            'username': user.username,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'full_name': user.get_full_name(),
            'email': user.email,
            'phone': user.phone,
            'gender': user.get_gender_display(),
            'gender_code': user.gender,
            'employee_id': user.employee_id,
            'position': user.position,
            'role': user.get_role_display(),
            'role_code': user.role,
            'department': {
                'id': user.department.id if user.department else None,
                'name': user.department.name if user.department else None,
                'code': user.department.code if user.department else None,
                'type': user.department.get_type_display() if user.department else None,
            } if user.department else None,
            'is_active': user.is_active,
            'is_staff': user.is_staff,
            'is_superuser': user.is_superuser,
            'date_joined': user.date_joined,
            'last_login': user.last_login,
        }
        return Response(data)
    
    def put(self, request, pk):
        user = get_object_or_404(CustomUser, pk=pk)
        self.check_object_permissions(request, user)
        
        data = request.data
        
        if not request.user.is_admin():
            allowed_fields = ['first_name', 'last_name', 'email', 'phone', 'position']
        else:
            allowed_fields = [
                'first_name', 'last_name', 'email', 'phone', 'position',
                'gender', 'employee_id', 'role', 'department', 'is_active'
            ]
        
        for field in allowed_fields:
            if field in data:
                if field == 'department' and data[field]:
                    dept = get_object_or_404(Department, pk=data[field])
                    user.department = dept
                else:
                    setattr(user, field, data[field])
        
        user.save()
        return Response({
            'message': '用户信息更新成功',
            'user': {
                'id': user.id,
                'username': user.username,
                'full_name': user.get_full_name(),
            }
        })


class ChangePasswordView(LoginRequiredMixin, APIView):
    """
    修改密码视图
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        user = request.user
        data = request.data
        
        old_password = data.get('old_password')
        new_password = data.get('new_password')
        confirm_password = data.get('confirm_password')
        
        if not old_password or not new_password or not confirm_password:
            return Response(
                {'error': '请填写所有必要字段'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if not user.check_password(old_password):
            return Response(
                {'error': '原密码错误'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if new_password != confirm_password:
            return Response(
                {'error': '两次输入的新密码不一致'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if len(new_password) < 8:
            return Response(
                {'error': '密码长度不能少于8位'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user.set_password(new_password)
        user.save()
        
        return Response({'message': '密码修改成功'})


class DepartmentUsersView(LoginRequiredMixin, APIView):
    """
    部门用户列表视图
    """
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request, department_id):
        department = get_object_or_404(Department, pk=department_id)
        
        if not request.user.is_admin() and request.user.department != department:
            return Response(
                {'error': '您没有权限查看此部门的用户列表'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        users = CustomUser.objects.filter(department=department)
        
        role = request.query_params.get('role')
        if role:
            users = users.filter(role=role)
        
        data = {
            'department': {
                'id': department.id,
                'name': department.name,
                'code': department.code,
            },
            'total_users': users.count(),
            'users': [
                {
                    'id': user.id,
                    'username': user.username,
                    'full_name': user.get_full_name(),
                    'email': user.email,
                    'phone': user.phone,
                    'employee_id': user.employee_id,
                    'position': user.position,
                    'role': user.get_role_display(),
                    'role_code': user.role,
                    'is_active': user.is_active,
                }
                for user in users
            ]
        }
        return Response(data)


import django.db.models as models
