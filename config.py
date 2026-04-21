import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'old-item-exchange-secret-key-2024'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(os.path.abspath(os.path.dirname(__file__)), 'app.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'static', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    ADMIN_PASSWORD = 'admin123'
    MAX_LOGIN_ATTEMPTS = 5
    LOCK_TIME_MINUTES = 30
    NOTIFICATION_RETENTION_DAYS = 30
