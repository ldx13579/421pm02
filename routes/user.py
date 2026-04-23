from flask import Blueprint, render_template, redirect, url_for, request, flash, current_app
from flask_login import login_required, current_user
from app import db
from models import User, Item, ExchangeRequest, Notification, Favorite, PointTransaction, Message, Review
import os
from werkzeug.utils import secure_filename
import re
from datetime import datetime, timedelta
from sqlalchemy import or_, and_

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')
MESSAGE_MAX_LENGTH = 500

SENSITIVE_WORDS = [
    '广告', '推销', '赌博', '色情', '暴力', '诈骗', '传销',
    '办证', '刻章', '代开', '发票', '贷款', '赌博', '色情',
    'fuck', 'shit', 'bitch', 'asshole', 'cunt', 'dick',
    '傻逼', '傻逼', '草泥马', '卧槽', '尼玛', '你妈',
    '去死', '滚蛋', '垃圾', '杂种', '操你', '日你'
]

user = Blueprint('user', __name__)

def allowed_file(filename):
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def contains_sensitive_word(text):
    if not text:
        return False
    text_lower = text.lower()
    for word in SENSITIVE_WORDS:
        if word.lower() in text_lower:
            return True
    return False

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
    
    reviewed_exchanges = set()
    reviews = Review.query.filter_by(reviewer_id=current_user.id).all()
    for review in reviews:
        reviewed_exchanges.add(review.exchange_id)
    
    return render_template('user/exchange_requests.html', 
                          sent_requests=sent_requests, 
                          received_requests=received_requests,
                          reviewed_exchanges=reviewed_exchanges)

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

@user.route('/points')
@login_required
def points():
    page = request.args.get('page', 1, type=int)
    transactions = PointTransaction.query.filter_by(
        user_id=current_user.id
    ).order_by(PointTransaction.created_at.desc()).paginate(page=page, per_page=20)
    
    return render_template('user/points.html', 
                          transactions=transactions,
                          points=current_user.points,
                          credit_level=current_user.get_credit_level_name(),
                          credit_score=current_user.credit_score)

@user.route('/messages')
@login_required
def messages():
    user_ids = set()
    
    sent_conversations = Message.query.filter_by(
        sender_id=current_user.id
    ).with_entities(Message.receiver_id).distinct().all()
    for conv in sent_conversations:
        user_ids.add(conv[0])
    
    received_conversations = Message.query.filter_by(
        receiver_id=current_user.id
    ).with_entities(Message.sender_id).distinct().all()
    for conv in received_conversations:
        user_ids.add(conv[0])
    
    conversations = []
    for user_id in user_ids:
        other_user = User.query.get(user_id)
        if other_user:
            last_message = Message.query.filter(
                or_(
                    and_(Message.sender_id == current_user.id, Message.receiver_id == user_id),
                    and_(Message.sender_id == user_id, Message.receiver_id == current_user.id)
                )
            ).order_by(Message.created_at.desc()).first()
            
            unread_count = Message.query.filter_by(
                sender_id=user_id,
                receiver_id=current_user.id,
                is_read=False
            ).count()
            
            conversations.append({
                'user': other_user,
                'last_message': last_message,
                'unread_count': unread_count
            })
    
    conversations.sort(key=lambda x: x['last_message'].created_at if x['last_message'] else datetime.min, reverse=True)
    
    return render_template('user/messages.html', conversations=conversations)

@user.route('/messages/<int:user_id>', methods=['GET', 'POST'])
@login_required
def chat(user_id):
    other_user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        content = request.form.get('content', '').strip()
        if content:
            if len(content) > MESSAGE_MAX_LENGTH:
                flash(f'消息内容不能超过{MESSAGE_MAX_LENGTH}字', 'danger')
                return redirect(url_for('user.chat', user_id=user_id))
            
            if contains_sensitive_word(content):
                flash('消息内容包含敏感词，请修改后重新发送', 'danger')
                return redirect(url_for('user.chat', user_id=user_id))
            
            exchange_id = request.form.get('exchange_id', type=int)
            
            message = Message(
                sender_id=current_user.id,
                receiver_id=user_id,
                content=content,
                related_exchange_id=exchange_id if exchange_id else None
            )
            db.session.add(message)
            db.session.commit()
            
            notification = Notification(
                user_id=user_id,
                title='收到新私信',
                content=f'用户 {current_user.username} 给您发送了一条消息',
                type='message',
                related_id=current_user.id
            )
            db.session.add(notification)
            db.session.commit()
        
        return redirect(url_for('user.chat', user_id=user_id))
    
    Message.query.filter_by(
        sender_id=user_id,
        receiver_id=current_user.id
    ).update({'is_read': True})
    db.session.commit()
    
    page = request.args.get('page', 1, type=int)
    messages_query = Message.query.filter(
        or_(
            and_(Message.sender_id == current_user.id, Message.receiver_id == user_id),
            and_(Message.sender_id == user_id, Message.receiver_id == current_user.id)
        )
    ).order_by(Message.created_at.asc())
    
    messages_paginated = messages_query.paginate(page=page, per_page=50)
    
    return render_template('user/chat.html', 
                          messages=messages_paginated.items, 
                          pagination=messages_paginated,
                          other_user=other_user)

@user.route('/messages/unread_count')
@login_required
def message_unread_count():
    count = Message.query.filter_by(receiver_id=current_user.id, is_read=False).count()
    return {'count': count}

@user.route('/review/<int:exchange_id>', methods=['GET', 'POST'])
@login_required
def review(exchange_id):
    exchange = ExchangeRequest.query.get_or_404(exchange_id)
    
    if exchange.status != 'completed':
        flash('只有已完成的置换才能评价', 'danger')
        return redirect(url_for('user.exchange_requests'))
    
    if current_user.id != exchange.requester_id and current_user.id != exchange.owner_id:
        flash('您没有权限评价此置换', 'danger')
        return redirect(url_for('user.exchange_requests'))
    
    existing_review = Review.query.filter_by(
        exchange_id=exchange_id,
        reviewer_id=current_user.id
    ).first()
    
    if existing_review:
        flash('您已评价过此置换', 'warning')
        return redirect(url_for('user.exchange_requests'))
    
    if current_user.id == exchange.requester_id:
        reviewee_id = exchange.owner_id
    else:
        reviewee_id = exchange.requester_id
    
    reviewee = User.query.get(reviewee_id)
    
    if request.method == 'POST':
        rating = request.form.get('rating', type=int)
        comment = request.form.get('comment', '').strip()
        
        if not rating or rating < 1 or rating > 5:
            flash('请选择有效的评分', 'danger')
            return redirect(url_for('user.review', exchange_id=exchange_id))
        
        if len(comment) > 500:
            flash('评价内容不能超过500字', 'danger')
            return redirect(url_for('user.review', exchange_id=exchange_id))
        
        if contains_sensitive_word(comment):
            flash('评价内容包含敏感词，请修改后重新提交', 'danger')
            return redirect(url_for('user.review', exchange_id=exchange_id))
        
        try:
            review = Review(
                exchange_id=exchange_id,
                reviewer_id=current_user.id,
                reviewee_id=reviewee_id,
                rating=rating,
                comment=comment
            )
            db.session.add(review)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            flash('您已评价过此置换', 'warning')
            return redirect(url_for('user.exchange_requests'))
        
        if reviewee:
            reviewee.update_credit_score()
            db.session.commit()
            
            notification = Notification(
                user_id=reviewee.id,
                title='收到新评价',
                content=f'用户 {current_user.username} 对您进行了评价，评分：{rating}星',
                type='review',
                related_id=exchange_id
            )
            db.session.add(notification)
            db.session.commit()
        
        flash('评价提交成功', 'success')
        return redirect(url_for('user.exchange_requests'))
    
    return render_template('user/review.html', 
                          exchange=exchange, 
                          reviewee=reviewee)

@user.route('/reviews')
@login_required
def reviews():
    page = request.args.get('page', 1, type=int)
    reviews_received = Review.query.filter_by(
        reviewee_id=current_user.id
    ).order_by(Review.created_at.desc()).paginate(page=page, per_page=20)
    
    avg_rating = 0
    if reviews_received.total > 0:
        total_rating = db.session.query(db.func.sum(Review.rating)).filter_by(
            reviewee_id=current_user.id
        ).scalar() or 0
        avg_rating = total_rating / reviews_received.total
    
    return render_template('user/reviews.html',
                          reviews=reviews_received,
                          avg_rating=round(avg_rating, 1),
                          credit_level=current_user.get_credit_level_name(),
                          credit_score=current_user.credit_score)
