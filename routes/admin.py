from flask import Blueprint, render_template, redirect, url_for, request, flash, current_app
from flask_login import login_required, current_user
from app import db
from models import User, Item, Category, ExchangeRequest, Notification, PointTransaction
from routes.main import admin_required
import os

def create_notification(user_id, title, content, type='system', related_id=None):
    notification = Notification(
        user_id=user_id,
        title=title,
        content=content,
        type=type,
        related_id=related_id
    )
    db.session.add(notification)
    db.session.commit()

admin = Blueprint('admin', __name__)

@admin.route('/admin/dashboard')
@login_required
@admin_required
def dashboard():
    user_count = User.query.count()
    item_count = Item.query.count()
    pending_items = Item.query.filter_by(is_approved=False).count()
    pending_exchanges = ExchangeRequest.query.filter_by(status='pending').count()
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()
    recent_items = Item.query.order_by(Item.created_at.desc()).limit(5).all()
    
    return render_template('admin/dashboard.html',
                          user_count=user_count,
                          item_count=item_count,
                          pending_items=pending_items,
                          pending_exchanges=pending_exchanges,
                          recent_users=recent_users,
                          recent_items=recent_items)

@admin.route('/admin/users')
@login_required
@admin_required
def users():
    page = request.args.get('page', 1, type=int)
    users = User.query.order_by(User.created_at.desc()).paginate(page=page, per_page=20)
    return render_template('admin/users.html', users=users)

@admin.route('/admin/user/<int:user_id>/toggle_status', methods=['POST'])
@login_required
@admin_required
def toggle_user_status(user_id):
    user = User.query.get_or_404(user_id)
    
    if user.is_admin:
        flash('不能修改管理员账号状态', 'danger')
        return redirect(url_for('admin.users'))
    
    user.is_active = not user.is_active
    db.session.commit()
    
    status = '启用' if user.is_active else '禁用'
    flash(f'用户 {user.username} 已{status}', 'success')
    return redirect(url_for('admin.users'))

@admin.route('/admin/items')
@login_required
@admin_required
def items():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', 'all')
    
    query = Item.query
    if status == 'pending':
        query = query.filter_by(is_approved=False)
    elif status == 'approved':
        query = query.filter_by(is_approved=True)
    elif status == 'available':
        query = query.filter_by(status='available')
    elif status == 'exchanged':
        query = query.filter_by(status='exchanged')
    elif status == 'offline':
        query = query.filter_by(status='offline')
    
    items = query.order_by(Item.created_at.desc()).paginate(page=page, per_page=20)
    return render_template('admin/items.html', items=items, current_status=status)

@admin.route('/admin/item/<int:item_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_item(item_id):
    item = Item.query.get_or_404(item_id)
    item.is_approved = True
    item.status = 'available'
    db.session.commit()
    
    notification = Notification(
        user_id=item.owner_id,
        title='物品审核通过',
        content=f'您的物品"{item.title}"已通过审核，现在可以被浏览和置换了',
        type='system',
        related_id=item.id
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('物品审核通过', 'success')
    return redirect(url_for('admin.items', status='pending'))

@admin.route('/admin/item/<int:item_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_item(item_id):
    item = Item.query.get_or_404(item_id)
    
    if item.image and item.image != 'default_item.png':
        image_path = os.path.join(current_app.config['UPLOAD_FOLDER'], item.image)
        if os.path.exists(image_path):
            os.remove(image_path)
    
    db.session.delete(item)
    db.session.commit()
    
    flash('物品已拒绝并删除', 'info')
    return redirect(url_for('admin.items', status='pending'))

@admin.route('/admin/item/<int:item_id>/toggle_status', methods=['POST'])
@login_required
@admin_required
def toggle_item_status(item_id):
    item = Item.query.get_or_404(item_id)
    
    if item.status == 'available':
        item.status = 'offline'
        flash('物品已下架', 'info')
    elif item.status == 'offline':
        if item.is_approved:
            item.status = 'available'
            flash('物品已上架', 'success')
        else:
            flash('物品未通过审核，无法上架', 'danger')
    
    db.session.commit()
    return redirect(url_for('admin.items'))

@admin.route('/admin/categories')
@login_required
@admin_required
def categories():
    categories = Category.query.order_by(Category.created_at.desc()).all()
    return render_template('admin/categories.html', categories=categories)

@admin.route('/admin/category/add', methods=['POST'])
@login_required
@admin_required
def add_category():
    name = request.form.get('name')
    description = request.form.get('description')
    
    if not name:
        flash('分类名称不能为空', 'danger')
        return redirect(url_for('admin.categories'))
    
    if Category.query.filter_by(name=name).first():
        flash('该分类已存在', 'danger')
        return redirect(url_for('admin.categories'))
    
    category = Category(name=name, description=description)
    db.session.add(category)
    db.session.commit()
    
    flash('分类添加成功', 'success')
    return redirect(url_for('admin.categories'))

@admin.route('/admin/category/<int:category_id>/edit', methods=['POST'])
@login_required
@admin_required
def edit_category(category_id):
    category = Category.query.get_or_404(category_id)
    name = request.form.get('name')
    description = request.form.get('description')
    
    if not name:
        flash('分类名称不能为空', 'danger')
        return redirect(url_for('admin.categories'))
    
    existing = Category.query.filter_by(name=name).first()
    if existing and existing.id != category_id:
        flash('该分类名称已存在', 'danger')
        return redirect(url_for('admin.categories'))
    
    category.name = name
    category.description = description
    db.session.commit()
    
    flash('分类更新成功', 'success')
    return redirect(url_for('admin.categories'))

@admin.route('/admin/category/<int:category_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_category(category_id):
    category = Category.query.get_or_404(category_id)
    
    if category.items.count() > 0:
        flash('该分类下还有物品，无法删除', 'danger')
        return redirect(url_for('admin.categories'))
    
    db.session.delete(category)
    db.session.commit()
    
    flash('分类删除成功', 'success')
    return redirect(url_for('admin.categories'))

@admin.route('/admin/exchanges')
@login_required
@admin_required
def exchanges():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', 'all')
    
    query = ExchangeRequest.query
    if status != 'all':
        query = query.filter_by(status=status)
    
    exchanges = query.order_by(ExchangeRequest.created_at.desc()).paginate(page=page, per_page=20)
    return render_template('admin/exchanges.html', exchanges=exchanges, current_status=status)

def award_points_for_exchange(exchange_id, points=20):
    exchange = ExchangeRequest.query.get(exchange_id)
    if not exchange:
        return False
    
    existing_count = PointTransaction.query.filter_by(
        related_id=exchange.id,
        type='exchange'
    ).count()
    
    if existing_count > 0:
        return False
    
    item = Item.query.get(exchange.item_id)
    item_title = item.title if item else '未知物品'
    
    requester = User.query.get(exchange.requester_id)
    owner = User.query.get(exchange.owner_id)
    
    if requester:
        requester.points = (requester.points or 0) + points
        transaction1 = PointTransaction(
            user_id=requester.id,
            amount=points,
            balance=requester.points,
            description=f'完成置换：{item_title}',
            type='exchange',
            related_id=exchange.id
        )
        db.session.add(transaction1)
    
    if owner:
        owner.points = (owner.points or 0) + points
        transaction2 = PointTransaction(
            user_id=owner.id,
            amount=points,
            balance=owner.points,
            description=f'完成置换：{item_title}',
            type='exchange',
            related_id=exchange.id
        )
        db.session.add(transaction2)
    
    return True

@admin.route('/admin/exchange/<int:exchange_id>/complete', methods=['POST'])
@login_required
@admin_required
def complete_exchange(exchange_id):
    exchange = ExchangeRequest.query.get_or_404(exchange_id)
    
    if exchange.status != 'accepted':
        flash('只有已接受的申请才能标记为完成', 'danger')
        return redirect(url_for('admin.exchanges'))
    
    item = Item.query.get(exchange.item_id)
    item_title = item.title if item else '未知物品'
    
    exchange.status = 'completed'
    db.session.flush()
    
    points_awarded = award_points_for_exchange(exchange.id, 20)
    
    requester = User.query.get(exchange.requester_id)
    owner = User.query.get(exchange.owner_id)
    
    if requester:
        create_notification(
            user_id=requester.id,
            title='置换完成获得积分',
            content=f'您与用户 {owner.username if owner else "未知"} 完成了置换"{item_title}"，获得20积分！',
            type='system',
            related_id=exchange.id
        )
    
    if owner:
        create_notification(
            user_id=owner.id,
            title='置换完成获得积分',
            content=f'您与用户 {requester.username if requester else "未知"} 完成了置换"{item_title}"，获得20积分！',
            type='system',
            related_id=exchange.id
        )
    
    db.session.commit()
    
    if points_awarded:
        flash('置换已标记为完成，双方已获得20积分', 'success')
    else:
        flash('置换已标记为完成', 'info')
    
    return redirect(url_for('admin.exchanges'))
