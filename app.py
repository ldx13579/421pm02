from flask import Flask, url_for, request, redirect, flash, current_app
from config import Config
from extensions import db, login_manager
from flask_wtf.csrf import CSRFProtect
from flask_login import current_user, logout_user
import os
from datetime import datetime, timedelta

csrf = CSRFProtect()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    login_manager.login_view = 'main.login'
    login_manager.login_message = '请先登录以访问此页面'
    
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    
    @app.context_processor
    def utility_processor():
        def get_avatar_url(avatar):
            if avatar:
                avatar_path = os.path.join(app.config['UPLOAD_FOLDER'], avatar)
                if os.path.exists(avatar_path):
                    return url_for('static', filename=f'uploads/{avatar}')
            return f"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='100' height='100' viewBox='0 0 100 100'%3E%3Cdefs%3E%3ClinearGradient id='grad' x1='0%25' y1='0%25' x2='100%25' y2='100%25'%3E%3Cstop offset='0%25' style='stop-color:%23667eea'/%3E%3Cstop offset='100%25' style='stop-color:%23764ba2'/%3E%3C/stop%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width='100' height='100' fill='url(%23grad)'/%3E%3Ccircle cx='50' cy='38' r='18' fill='white' fill-opacity='0.9'/%3E%3Cellipse cx='50' cy='90' rx='30' ry='25' fill='white' fill-opacity='0.9'/%3E%3C/svg%3E"
        
        def get_item_image_url(image):
            if image:
                image_path = os.path.join(app.config['UPLOAD_FOLDER'], image)
                if os.path.exists(image_path):
                    return url_for('static', filename=f'uploads/{image}')
            return f"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='200' viewBox='0 0 300 200'%3E%3Cdefs%3E%3ClinearGradient id='itemGrad' x1='0%25' y1='0%25' x2='100%25' y2='100%25'%3E%3Cstop offset='0%25' style='stop-color:%23f5f7fa'/%3E%3Cstop offset='100%25' style='stop-color:%23c3cfe2'/%3E%3C/stop%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width='300' height='200' fill='url(%23itemGrad)'/%3E%3Ctext x='150' y='110' font-family='Arial' font-size='40' fill='%23999' text-anchor='middle'%3E%3Ctspan%3E📦%3C/tspan%3E%3C/text%3E%3Ctext x='150' y='140' font-family='Arial' font-size='14' fill='%23999' text-anchor='middle'%3E暂无图片%3C/text%3E%3C/svg%3E"
        
        return dict(get_avatar_url=get_avatar_url, get_item_image_url=get_item_image_url)
    
    @app.before_request
    def check_user_status_and_cleanup():
        from models import Notification, ExchangeRequest
        
        if current_user.is_authenticated:
            from models import User
            user = User.query.get(current_user.id)
            if user and not user.is_active:
                logout_user()
                flash('您的账号已被禁用，请联系管理员', 'danger')
                return redirect(url_for('main.login'))
        
        if request.endpoint == 'main.index':
            cutoff_days = app.config.get('NOTIFICATION_RETENTION_DAYS', 30)
            cutoff_date = datetime.utcnow() - timedelta(days=cutoff_days)
            Notification.query.filter(
                Notification.is_read == True,
                Notification.created_at < cutoff_date
            ).delete()
            
            ExchangeRequest.query.filter(
                ExchangeRequest.status == 'completed',
                ExchangeRequest.updated_at < cutoff_date
            ).delete()
            
            db.session.commit()
    
    from routes.main import main
    from routes.user import user
    from routes.admin import admin
    from routes.item import item
    
    app.register_blueprint(main)
    app.register_blueprint(user)
    app.register_blueprint(admin)
    app.register_blueprint(item)
    
    with app.app_context():
        db.create_all()
        init_database()
    
    return app

def init_database():
    from models import Category
    
    if Category.query.count() == 0:
        default_categories = [
            {'name': '电子产品', 'description': '手机、电脑、相机等电子设备'},
            {'name': '家居用品', 'description': '家具、厨具、生活用品等'},
            {'name': '书籍文具', 'description': '图书、文具、办公用品等'},
            {'name': '服装鞋帽', 'description': '衣服、鞋子、包包、配饰等'},
            {'name': '运动户外', 'description': '运动器材、户外装备等'},
            {'name': '其他', 'description': '其他类型的闲置物品'}
        ]
        
        for cat in default_categories:
            category = Category(name=cat['name'], description=cat['description'])
            db.session.add(category)
        
        db.session.commit()
        print("默认分类已初始化")

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, port=5000)
