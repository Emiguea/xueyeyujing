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
    gpa_trends = db.relationship('GPATrend', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    score_alerts = db.relationship('ScoreAlert', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    comprehensive_alerts = db.relationship('ComprehensiveAlert', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    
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

class Course(db.Model):
    __tablename__ = 'courses'
    
    id = db.Column(db.Integer, primary_key=True)
    course_code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    course_name = db.Column(db.String(100), nullable=False)
    credits = db.Column(db.Float, default=1.0)
    course_type = db.Column(db.String(20))
    department = db.Column(db.String(100))
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    prerequisites = db.relationship(
        'Prerequisite',
        foreign_keys='Prerequisite.course_id',
        backref='course',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )
    is_prerequisite_for = db.relationship(
        'Prerequisite',
        foreign_keys='Prerequisite.prerequisite_id',
        backref='prerequisite_course',
        lazy='dynamic'
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'course_code': self.course_code,
            'course_name': self.course_name,
            'credits': self.credits,
            'course_type': self.course_type,
            'department': self.department,
            'description': self.description,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

class Prerequisite(db.Model):
    __tablename__ = 'prerequisites'
    
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False, index=True)
    prerequisite_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False, index=True)
    min_grade = db.Column(db.Float, default=60.0)
    dependency_level = db.Column(db.String(20), default='strong')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('course_id', 'prerequisite_id', name='_course_prerequisite_uc'),
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'course_id': self.course_id,
            'prerequisite_id': self.prerequisite_id,
            'min_grade': self.min_grade,
            'dependency_level': self.dependency_level,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

class GPATrend(db.Model):
    __tablename__ = 'gpa_trends'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), db.ForeignKey('students.student_id'), nullable=False, index=True)
    semester = db.Column(db.String(20), nullable=False)
    gpa = db.Column(db.Float, nullable=False)
    gpa_100 = db.Column(db.Float)
    total_credits = db.Column(db.Float, default=0)
    earned_credits = db.Column(db.Float, default=0)
    trend_change = db.Column(db.Float)
    trend_direction = db.Column(db.String(10))
    is_warning = db.Column(db.Boolean, default=False)
    warning_level = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'semester': self.semester,
            'gpa': self.gpa,
            'gpa_100': self.gpa_100,
            'total_credits': self.total_credits,
            'earned_credits': self.earned_credits,
            'trend_change': self.trend_change,
            'trend_direction': self.trend_direction,
            'is_warning': self.is_warning,
            'warning_level': self.warning_level,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

class ScoreAlert(db.Model):
    __tablename__ = 'score_alerts'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), db.ForeignKey('students.student_id'), nullable=False, index=True)
    subject = db.Column(db.String(100), nullable=False)
    alert_type = db.Column(db.String(30), nullable=False)
    alert_description = db.Column(db.Text)
    current_score = db.Column(db.Float)
    previous_score = db.Column(db.Float)
    score_drop = db.Column(db.Float)
    drop_percentage = db.Column(db.Float)
    comparison_type = db.Column(db.String(20))
    severity = db.Column(db.Integer, default=1)
    is_resolved = db.Column(db.Boolean, default=False)
    resolved_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'subject': self.subject,
            'alert_type': self.alert_type,
            'alert_description': self.alert_description,
            'current_score': self.current_score,
            'previous_score': self.previous_score,
            'score_drop': self.score_drop,
            'drop_percentage': self.drop_percentage,
            'comparison_type': self.comparison_type,
            'severity': self.severity,
            'is_resolved': self.is_resolved,
            'resolved_at': self.resolved_at.strftime('%Y-%m-%d %H:%M:%S') if self.resolved_at else None,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

class ChainAlert(db.Model):
    __tablename__ = 'chain_alerts'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), db.ForeignKey('students.student_id'), nullable=False, index=True)
    root_course = db.Column(db.String(100), nullable=False)
    root_course_score = db.Column(db.Float)
    affected_course = db.Column(db.String(100), nullable=False)
    affected_course_score = db.Column(db.Float)
    dependency_chain = db.Column(db.Text)
    chain_length = db.Column(db.Integer, default=1)
    risk_estimate = db.Column(db.Float)
    intervention_suggestion = db.Column(db.Text)
    is_resolved = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'root_course': self.root_course,
            'root_course_score': self.root_course_score,
            'affected_course': self.affected_course,
            'affected_course_score': self.affected_course_score,
            'dependency_chain': self.dependency_chain,
            'chain_length': self.chain_length,
            'risk_estimate': self.risk_estimate,
            'intervention_suggestion': self.intervention_suggestion,
            'is_resolved': self.is_resolved,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

class ComprehensiveAlert(db.Model):
    __tablename__ = 'comprehensive_alerts'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(20), db.ForeignKey('students.student_id'), nullable=False, index=True)
    comprehensive_risk_score = db.Column(db.Float, nullable=False)
    risk_level = db.Column(db.Integer, default=0)
    
    gpa_trend_score = db.Column(db.Float, default=0)
    gpa_trend_weight = db.Column(db.Float, default=0.35)
    
    score_drop_score = db.Column(db.Float, default=0)
    score_drop_weight = db.Column(db.Float, default=0.35)
    
    chain_risk_score = db.Column(db.Float, default=0)
    chain_risk_weight = db.Column(db.Float, default=0.30)
    
    decision_tree_risk = db.Column(db.Integer)
    decision_tree_probability = db.Column(db.Float)
    
    alert_details = db.Column(db.Text)
    intervention_priority = db.Column(db.Integer, default=3)
    intervention_suggestions = db.Column(db.Text)
    
    is_acknowledged = db.Column(db.Boolean, default=False)
    acknowledged_by = db.Column(db.String(50))
    acknowledged_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'comprehensive_risk_score': self.comprehensive_risk_score,
            'risk_level': self.risk_level,
            'gpa_trend_score': self.gpa_trend_score,
            'gpa_trend_weight': self.gpa_trend_weight,
            'score_drop_score': self.score_drop_score,
            'score_drop_weight': self.score_drop_weight,
            'chain_risk_score': self.chain_risk_score,
            'chain_risk_weight': self.chain_risk_weight,
            'decision_tree_risk': self.decision_tree_risk,
            'decision_tree_probability': self.decision_tree_probability,
            'alert_details': self.alert_details,
            'intervention_priority': self.intervention_priority,
            'intervention_suggestions': self.intervention_suggestions,
            'is_acknowledged': self.is_acknowledged,
            'acknowledged_by': self.acknowledged_by,
            'acknowledged_at': self.acknowledged_at.strftime('%Y-%m-%d %H:%M:%S') if self.acknowledged_at else None,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None
        }
