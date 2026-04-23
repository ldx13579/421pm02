from datetime import datetime
from extensions import db, login_manager
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    phone = db.Column(db.String(20))
    avatar = db.Column(db.String(200), default='default_avatar.png')
    address = db.Column(db.String(200))
    is_active = db.Column(db.Boolean, default=True)
    is_admin = db.Column(db.Boolean, default=False)
    points = db.Column(db.Integer, default=100)
    credit_score = db.Column(db.Integer, default=100)
    credit_level = db.Column(db.Integer, default=1)
    failed_login_attempts = db.Column(db.Integer, default=0)
    lock_until = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    items = db.relationship('Item', backref='owner', lazy='dynamic')
    favorites = db.relationship('Favorite', backref='user', lazy='dynamic')
    exchange_requests = db.relationship('ExchangeRequest', backref='requester', lazy='dynamic', foreign_keys='ExchangeRequest.requester_id')
    received_requests = db.relationship('ExchangeRequest', backref='owner', lazy='dynamic', foreign_keys='ExchangeRequest.owner_id')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic')
    sent_messages = db.relationship('Message', backref='sender', lazy='dynamic', foreign_keys='Message.sender_id')
    received_messages = db.relationship('Message', backref='receiver', lazy='dynamic', foreign_keys='Message.receiver_id')
    point_transactions = db.relationship('PointTransaction', backref='user', lazy='dynamic')
    reviews_given = db.relationship('Review', backref='reviewer', lazy='dynamic', foreign_keys='Review.reviewer_id')
    reviews_received = db.relationship('Review', backref='reviewee', lazy='dynamic', foreign_keys='Review.reviewee_id')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_credit_level_name(self):
        levels = {
            1: '新手',
            2: '初级',
            3: '中级',
            4: '高级',
            5: '信誉达人'
        }
        return levels.get(self.credit_level, '新手')
    
    def add_points(self, amount, description='', related_id=None):
        self.points += amount
        transaction = PointTransaction(
            user_id=self.id,
            amount=amount,
            balance=self.points,
            description=description,
            related_id=related_id
        )
        db.session.add(transaction)
        return transaction
    
    def update_credit_score(self):
        reviews = Review.query.filter_by(reviewee_id=self.id).all()
        if not reviews:
            self.credit_score = 100
            self.credit_level = 1
            return
        
        total_rating = sum(r.rating for r in reviews)
        avg_rating = total_rating / len(reviews)
        self.credit_score = int(50 + avg_rating * 10)
        
        if self.credit_score >= 140:
            self.credit_level = 5
        elif self.credit_score >= 120:
            self.credit_level = 4
        elif self.credit_score >= 105:
            self.credit_level = 3
        elif self.credit_score >= 90:
            self.credit_level = 2
        else:
            self.credit_level = 1
    
    def __repr__(self):
        return f'<User {self.username}>'

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    items = db.relationship('Item', backref='category', lazy='dynamic')
    
    def __repr__(self):
        return f'<Category {self.name}>'

class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    image = db.Column(db.String(200), default='default_item.png')
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='available')
    is_approved = db.Column(db.Boolean, default=False)
    views = db.Column(db.Integer, default=0)
    exchange_wish = db.Column(db.String(200))
    location = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    favorites = db.relationship('Favorite', backref='item', lazy='dynamic', cascade='all, delete-orphan')
    exchange_requests = db.relationship('ExchangeRequest', backref='item', lazy='dynamic', cascade='all, delete-orphan', foreign_keys='ExchangeRequest.item_id')
    
    def __repr__(self):
        return f'<Item {self.title}>'

class Favorite(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'item_id'), )
    
    def __repr__(self):
        return f'<Favorite user_id={self.user_id}, item_id={self.item_id}>'

class ExchangeRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    offer_item_id = db.Column(db.Integer, db.ForeignKey('item.id'))
    message = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    offer_item = db.relationship('Item', foreign_keys=[offer_item_id])
    
    def __repr__(self):
        return f'<ExchangeRequest id={self.id}, status={self.status}>'

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(20), default='system')
    is_read = db.Column(db.Boolean, default=False)
    related_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Notification user_id={self.user_id}, title={self.title}>'

class PointTransaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    balance = db.Column(db.Integer, nullable=False)
    description = db.Column(db.String(200))
    type = db.Column(db.String(20), default='exchange')
    related_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<PointTransaction user_id={self.user_id}, amount={self.amount}>'

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    receiver_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    related_exchange_id = db.Column(db.Integer, db.ForeignKey('exchange_request.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    related_exchange = db.relationship('ExchangeRequest', backref='messages')
    
    def __repr__(self):
        return f'<Message from={self.sender_id} to={self.receiver_id}>'

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    exchange_id = db.Column(db.Integer, db.ForeignKey('exchange_request.id'), nullable=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    reviewee_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    exchange = db.relationship('ExchangeRequest', backref='reviews')
    
    __table_args__ = (db.UniqueConstraint('exchange_id', 'reviewer_id'), )
    
    def __repr__(self):
        return f'<Review exchange={self.exchange_id}, rating={self.rating}>'

@login_manager.user_loader
def load_user(user_id):
    user = User.query.get(int(user_id))
    if user and not user.is_active:
        return None
    return user
