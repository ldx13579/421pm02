from flask import Blueprint, render_template, redirect, url_for, request, flash, session, current_app
from flask_login import login_user, logout_user, login_required, current_user
from app import db
from models import User, Item, Category
from functools import wraps
from datetime import datetime, timedelta
import re

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')

main = Blueprint('main', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('您没有权限访问此页面', 'danger')
            return redirect(url_for('main.login'))
        return f(*args, **kwargs)
    return decorated_function

@main.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    items = Item.query.filter_by(is_approved=True, status='available').order_by(Item.created_at.desc()).paginate(page=page, per_page=8)
    categories = Category.query.all()
    return render_template('index.html', items=items, categories=categories)

@main.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user:
            now = datetime.utcnow()
            
            if user.lock_until and user.lock_until > now:
                remaining_minutes = int((user.lock_until - now).total_seconds() / 60) + 1
                flash(f'账号已被临时锁定，请在 {remaining_minutes} 分钟后重试', 'danger')
                return redirect(url_for('main.login'))
            
            if not user.is_active:
                flash('您的账号已被禁用，请联系管理员', 'danger')
                return redirect(url_for('main.login'))
            
            if user.check_password(password):
                user.failed_login_attempts = 0
                user.lock_until = None
                db.session.commit()
                login_user(user)
                next_page = request.args.get('next')
                return redirect(next_page or url_for('main.index'))
            else:
                user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
                remaining_attempts = current_app.config.get('MAX_LOGIN_ATTEMPTS', 5) - user.failed_login_attempts
                
                if remaining_attempts <= 0:
                    lock_minutes = current_app.config.get('LOCK_TIME_MINUTES', 30)
                    user.lock_until = now + timedelta(minutes=lock_minutes)
                    user.failed_login_attempts = 0
                    flash(f'密码错误次数过多，账号已被临时锁定 {lock_minutes} 分钟', 'danger')
                else:
                    flash(f'用户名或密码错误，还剩 {remaining_attempts} 次尝试机会', 'danger')
                
                db.session.commit()
        else:
            flash('用户名或密码错误', 'danger')
    
    return render_template('login.html')

@main.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if password != confirm_password:
            flash('两次输入的密码不一致', 'danger')
            return redirect(url_for('main.register'))
        
        if not EMAIL_REGEX.match(email):
            flash('请输入有效的邮箱地址', 'danger')
            return redirect(url_for('main.register'))
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'danger')
            return redirect(url_for('main.register'))
        
        if User.query.filter_by(email=email).first():
            flash('邮箱已被注册', 'danger')
            return redirect(url_for('main.register'))
        
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        flash('注册成功，请登录', 'success')
        return redirect(url_for('main.login'))
    
    return render_template('register.html')

@main.route('/logout')
@login_required
def logout():
    logout_user()
    flash('您已成功登出', 'info')
    return redirect(url_for('main.index'))

@main.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if current_user.is_authenticated and current_user.is_admin:
        return redirect(url_for('admin.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password) and user.is_admin:
            login_user(user)
            return redirect(url_for('admin.dashboard'))
        else:
            flash('管理员账号或密码错误', 'danger')
    
    return render_template('admin/login.html')

@main.route('/search')
def search():
    keyword = request.args.get('keyword', '')
    category_id = request.args.get('category_id', type=int)
    page = request.args.get('page', 1, type=int)
    
    query = Item.query.filter_by(is_approved=True, status='available')
    
    if keyword:
        query = query.filter(
            db.or_(
                Item.title.contains(keyword),
                Item.description.contains(keyword)
            )
        )
    
    if category_id:
        query = query.filter_by(category_id=category_id)
    
    items = query.order_by(Item.created_at.desc()).paginate(page=page, per_page=12)
    categories = Category.query.all()
    
    return render_template('search.html', items=items, categories=categories, 
                          keyword=keyword, selected_category=category_id)
