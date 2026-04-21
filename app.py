from flask import Flask
from config import Config
from extensions import db, login_manager
import os

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'main.login'
    login_manager.login_message = '请先登录以访问此页面'
    
    if not os.path.exists(app.config['UPLOAD_FOLDER']):
        os.makedirs(app.config['UPLOAD_FOLDER'])
    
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
