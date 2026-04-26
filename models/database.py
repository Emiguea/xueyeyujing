from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Student(db.Model):
    __tablename__ = 'students'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(50), nullable=False)
    class_name = db.Column(db.String(50))
    major = db.Column(db.String(100))
    grade = db.Column(db.String(10))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    scores = db.relationship('Score', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    attendances = db.relationship('Attendance', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    predictions = db.relationship('Prediction', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'name': self.name,
            'class_name': self.class_name,
            'major': self.major,
            'grade': self.grade,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None
        }

class Score(db.Model):
    __tablename__ = 'scores'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), db.ForeignKey('students.student_id'), nullable=False, index=True)
    subject = db.Column(db.String(100), nullable=False)
    exam_type = db.Column(db.String(20))
    score = db.Column(db.Float)
    exam_date = db.Column(db.Date)
    semester = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'subject': self.subject,
            'exam_type': self.exam_type,
            'score': self.score,
            'exam_date': self.exam_date.strftime('%Y-%m-%d') if self.exam_date else None,
            'semester': self.semester,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

class Attendance(db.Model):
    __tablename__ = 'attendances'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), db.ForeignKey('students.student_id'), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False)
    course = db.Column(db.String(100))
    semester = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'date': self.date.strftime('%Y-%m-%d') if self.date else None,
            'status': self.status,
            'course': self.course,
            'semester': self.semester,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

class Prediction(db.Model):
    __tablename__ = 'predictions'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), db.ForeignKey('students.student_id'), nullable=False, index=True)
    risk_level = db.Column(db.Integer, nullable=False)
    risk_probability = db.Column(db.Float)
    prediction_date = db.Column(db.DateTime, default=datetime.utcnow)
    model_version = db.Column(db.String(20))
    
    features = db.relationship('PredictionFeature', backref='prediction', lazy='dynamic', cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'risk_level': self.risk_level,
            'risk_probability': self.risk_probability,
            'prediction_date': self.prediction_date.strftime('%Y-%m-%d %H:%M:%S') if self.prediction_date else None,
            'model_version': self.model_version
        }

class PredictionFeature(db.Model):
    __tablename__ = 'prediction_features'
    
    id = db.Column(db.Integer, primary_key=True)
    prediction_id = db.Column(db.Integer, db.ForeignKey('predictions.id'), nullable=False)
    feature_name = db.Column(db.String(50), nullable=False)
    feature_value = db.Column(db.Float, nullable=False)
    importance = db.Column(db.Float)
    
    def to_dict(self):
        return {
            'id': self.id,
            'feature_name': self.feature_name,
            'feature_value': self.feature_value,
            'importance': self.importance
        }
