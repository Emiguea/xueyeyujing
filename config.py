import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'academic-early-warning-system-2024'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(BASE_DIR, 'data', 'students.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'xls'}
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    
    RISK_LEVELS = {
        0: {'name': '低风险', 'color': '#52c41a', 'description': '学生表现良好，无学业风险'},
        1: {'name': '中风险', 'color': '#faad14', 'description': '学生存在潜在学业问题，需要关注'},
        2: {'name': '高风险', 'color': '#f5222d', 'description': '学生学业风险较高，需要及时干预'}
    }
    
    FEATURE_COLUMNS = [
        'avg_score', 'fail_count', 'attendance_rate', 
        'homework_submit_rate', 'exam_score_trend'
    ]
