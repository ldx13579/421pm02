from flask import Blueprint, render_template, redirect, url_for, request, flash, current_app, jsonify
from flask_login import login_required, current_user
from app import db
from models import Item, Category, Favorite, ExchangeRequest, Notification, User, Review, Message
import os
from werkzeug.utils import secure_filename
from datetime import datetime

item = Blueprint('item', __name__)

def allowed_file(filename):
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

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

@item.route('/item/<int:item_id>')
def detail(item_id):
    item = Item.query.get_or_404(item_id)
    item.views += 1
    db.session.commit()
    
    is_favorited = False
    if current_user.is_authenticated:
        is_favorited = Favorite.query.filter_by(user_id=current_user.id, item_id=item_id).first() is not None
    
    return render_template('item/detail.html', item=item, is_favorited=is_favorited)

@item.route('/item/publish', methods=['GET', 'POST'])
@login_required
def publish():
    categories = Category.query.all()
    
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        category_id = request.form.get('category_id', type=int)
        exchange_wish = request.form.get('exchange_wish')
        location = request.form.get('location')
        
        if not title or not description or not category_id:
            flash('请填写完整的物品信息', 'danger')
            return redirect(url_for('item.publish'))
        
        item = Item(
            title=title,
            description=description,
            category_id=category_id,
            owner_id=current_user.id,
            exchange_wish=exchange_wish,
            location=location
        )
        
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                filename = f"item_{timestamp}_{filename}"
                file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)
                item.image = filename
        
        db.session.add(item)
        db.session.commit()
        
        flash('物品发布成功，等待管理员审核', 'success')
        return redirect(url_for('user.my_items'))
    
    return render_template('item/publish.html', categories=categories)

@item.route('/item/<int:item_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(item_id):
    item = Item.query.get_or_404(item_id)
    
    if item.owner_id != current_user.id:
        flash('您没有权限编辑此物品', 'danger')
        return redirect(url_for('main.index'))
    
    categories = Category.query.all()
    
    if request.method == 'POST':
        item.title = request.form.get('title')
        item.description = request.form.get('description')
        item.category_id = request.form.get('category_id', type=int)
        item.exchange_wish = request.form.get('exchange_wish')
        item.location = request.form.get('location')
        
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                if item.image and item.image != 'default_item.png':
                    old_path = os.path.join(current_app.config['UPLOAD_FOLDER'], item.image)
                    if os.path.exists(old_path):
                        os.remove(old_path)
                
                filename = secure_filename(file.filename)
                timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                filename = f"item_{timestamp}_{filename}"
                file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)
                item.image = filename
        
        item.is_approved = False
        db.session.commit()
        
        flash('物品信息更新成功，需要重新审核', 'success')
        return redirect(url_for('user.my_items'))
    
    return render_template('item/edit.html', item=item, categories=categories)

@item.route('/item/<int:item_id>/offline', methods=['POST'])
@login_required
def offline(item_id):
    item = Item.query.get_or_404(item_id)
    
    if item.owner_id != current_user.id:
        flash('您没有权限操作此物品', 'danger')
        return redirect(url_for('main.index'))
    
    item.status = 'offline'
    db.session.commit()
    
    flash('物品已下架', 'info')
    return redirect(url_for('user.my_items'))

@item.route('/item/<int:item_id>/online', methods=['POST'])
@login_required
def online(item_id):
    item = Item.query.get_or_404(item_id)
    
    if item.owner_id != current_user.id:
        flash('您没有权限操作此物品', 'danger')
        return redirect(url_for('main.index'))
    
    if not item.is_approved:
        flash('物品尚未通过审核，无法上架', 'danger')
        return redirect(url_for('user.my_items'))
    
    item.status = 'available'
    db.session.commit()
    
    flash('物品已上架', 'success')
    return redirect(url_for('user.my_items'))

@item.route('/item/<int:item_id>/delete', methods=['POST'])
@login_required
def delete(item_id):
    item = Item.query.get_or_404(item_id)
    
    if item.owner_id != current_user.id:
        flash('您没有权限删除此物品', 'danger')
        return redirect(url_for('main.index'))
    
    if item.image and item.image != 'default_item.png':
        image_path = os.path.join(current_app.config['UPLOAD_FOLDER'], item.image)
        if os.path.exists(image_path):
            os.remove(image_path)
    
    db.session.delete(item)
    db.session.commit()
    
    flash('物品已删除', 'info')
    return redirect(url_for('user.my_items'))

@item.route('/item/<int:item_id>/favorite', methods=['POST'])
@login_required
def toggle_favorite(item_id):
    item = Item.query.get_or_404(item_id)
    favorite = Favorite.query.filter_by(user_id=current_user.id, item_id=item_id).first()
    
    if favorite:
        db.session.delete(favorite)
        flash('已取消收藏', 'info')
    else:
        favorite = Favorite(user_id=current_user.id, item_id=item_id)
        db.session.add(favorite)
        flash('收藏成功', 'success')
    
    db.session.commit()
    return redirect(url_for('item.detail', item_id=item_id))

@item.route('/item/<int:item_id>/exchange', methods=['GET', 'POST'])
@login_required
def exchange(item_id):
    item = Item.query.get_or_404(item_id)
    
    if item.owner_id == current_user.id:
        flash('不能对自己的物品发起置换申请', 'danger')
        return redirect(url_for('item.detail', item_id=item_id))
    
    if item.status != 'available' or not item.is_approved:
        flash('该物品当前不可置换', 'danger')
        return redirect(url_for('item.detail', item_id=item_id))
    
    existing_request = ExchangeRequest.query.filter_by(
        item_id=item_id,
        requester_id=current_user.id,
        status='pending'
    ).first()
    
    if existing_request:
        flash('您已有一个待处理的置换申请', 'warning')
        return redirect(url_for('user.exchange_requests'))
    
    my_available_items = Item.query.filter_by(
        owner_id=current_user.id,
        status='available',
        is_approved=True
    ).all()
    
    if request.method == 'POST':
        offer_item_id = request.form.get('offer_item_id', type=int)
        message = request.form.get('message')
        
        exchange_request = ExchangeRequest(
            item_id=item_id,
            requester_id=current_user.id,
            owner_id=item.owner_id,
            offer_item_id=offer_item_id if offer_item_id else None,
            message=message
        )
        
        db.session.add(exchange_request)
        db.session.commit()
        
        create_notification(
            user_id=item.owner_id,
            title='收到新的置换申请',
            content=f'用户 {current_user.username} 对您的物品"{item.title}"发起了置换申请',
            type='exchange',
            related_id=exchange_request.id
        )
        
        flash('置换申请已发送，等待对方回复', 'success')
        return redirect(url_for('user.exchange_requests'))
    
    return render_template('item/exchange.html', item=item, my_items=my_available_items)

@item.route('/exchange_request/<int:request_id>/<action>', methods=['POST'])
@login_required
def handle_exchange(request_id, action):
    exchange_request = ExchangeRequest.query.get_or_404(request_id)
    
    if exchange_request.owner_id != current_user.id:
        flash('您没有权限处理此申请', 'danger')
        return redirect(url_for('user.exchange_requests'))
    
    if exchange_request.status != 'pending':
        flash('此申请已处理', 'warning')
        return redirect(url_for('user.exchange_requests'))
    
    if action == 'accept':
        exchange_request.status = 'accepted'
        exchange_request.item.status = 'exchanged'
        
        if exchange_request.offer_item_id:
            offer_item = Item.query.get(exchange_request.offer_item_id)
            if offer_item:
                offer_item.status = 'exchanged'
        
        create_notification(
            user_id=exchange_request.requester_id,
            title='置换申请已被接受',
            content=f'您对物品"{exchange_request.item.title}"的置换申请已被接受，请联系对方完成置换',
            type='exchange',
            related_id=exchange_request.id
        )
        
        flash('已接受置换申请', 'success')
    
    elif action == 'reject':
        exchange_request.status = 'rejected'
        
        create_notification(
            user_id=exchange_request.requester_id,
            title='置换申请被拒绝',
            content=f'您对物品"{exchange_request.item.title}"的置换申请被拒绝了',
            type='exchange',
            related_id=exchange_request.id
        )
        
        flash('已拒绝置换申请', 'info')
    
    else:
        flash('无效操作', 'danger')
        return redirect(url_for('user.exchange_requests'))
    
    db.session.commit()
    return redirect(url_for('user.exchange_requests'))
