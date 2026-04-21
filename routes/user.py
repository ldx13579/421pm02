from flask import Blueprint, render_template, redirect, url_for, request, flash, current_app
from flask_login import login_required, current_user
from app import db
from models import User, Item, ExchangeRequest, Notification, Favorite
import os
from werkzeug.utils import secure_filename
import re

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')

user = Blueprint('user', __name__)

def allowed_file(filename):
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@user.route('/profile')
@login_required
def profile():
    return render_template('user/profile.html')

@user.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    if request.method == 'POST':
        email = request.form.get('email')
        phone = request.form.get('phone')
        address = request.form.get('address')
        
        if not EMAIL_REGEX.match(email):
            flash('请输入有效的邮箱地址', 'danger')
            return redirect(url_for('user.edit_profile'))
        
        existing_user = User.query.filter_by(email=email).first()
        if existing_user and existing_user.id != current_user.id:
            flash('邮箱已被其他用户使用', 'danger')
            return redirect(url_for('user.edit_profile'))
        
        current_user.email = email
        current_user.phone = phone
        current_user.address = address
        
        if 'avatar' in request.files:
            file = request.files['avatar']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                filename = f"user_{current_user.id}_{filename}"
                file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
                file.save(file_path)
                current_user.avatar = filename
        
        db.session.commit()
        flash('个人信息更新成功', 'success')
        return redirect(url_for('user.profile'))
    
    return render_template('user/edit_profile.html')

@user.route('/profile/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        old_password = request.form.get('old_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        if not current_user.check_password(old_password):
            flash('原密码错误', 'danger')
            return redirect(url_for('user.change_password'))
        
        if new_password != confirm_password:
            flash('两次输入的新密码不一致', 'danger')
            return redirect(url_for('user.change_password'))
        
        current_user.set_password(new_password)
        db.session.commit()
        flash('密码修改成功', 'success')
        return redirect(url_for('user.profile'))
    
    return render_template('user/change_password.html')

@user.route('/my_items')
@login_required
def my_items():
    page = request.args.get('page', 1, type=int)
    items = Item.query.filter_by(owner_id=current_user.id).order_by(Item.created_at.desc()).paginate(page=page, per_page=10)
    return render_template('user/my_items.html', items=items)

@user.route('/favorites')
@login_required
def favorites():
    page = request.args.get('page', 1, type=int)
    favorites = Favorite.query.filter_by(user_id=current_user.id).order_by(Favorite.created_at.desc()).paginate(page=page, per_page=12)
    return render_template('user/favorites.html', favorites=favorites)

@user.route('/exchange_requests')
@login_required
def exchange_requests():
    page = request.args.get('page', 1, type=int)
    sent_requests = ExchangeRequest.query.filter_by(requester_id=current_user.id).order_by(ExchangeRequest.created_at.desc()).paginate(page=page, per_page=10)
    received_requests = ExchangeRequest.query.filter_by(owner_id=current_user.id).order_by(ExchangeRequest.created_at.desc()).all()
    return render_template('user/exchange_requests.html', sent_requests=sent_requests, received_requests=received_requests)

@user.route('/notifications')
@login_required
def notifications():
    page = request.args.get('page', 1, type=int)
    notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).paginate(page=page, per_page=20)
    
    for notification in notifications.items:
        if not notification.is_read:
            notification.is_read = True
    db.session.commit()
    
    return render_template('user/notifications.html', notifications=notifications)

@user.route('/notifications/unread_count')
@login_required
def unread_count():
    count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    return {'count': count}
