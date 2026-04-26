import os
import pandas as pd
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
from config import Config
from models.database import db, Student, Score, Attendance, Prediction, PredictionFeature
from models.decision_tree import AcademicWarningModel, generate_sample_data
import io

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(os.path.join('data'), exist_ok=True)
os.makedirs(os.path.join('models', 'trained'), exist_ok=True)

model = AcademicWarningModel()

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/students', methods=['GET'])
def get_students():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    search = request.args.get('search', '')
    
    query = Student.query
    if search:
        query = query.filter(
            (Student.student_id.contains(search)) |
            (Student.name.contains(search)) |
            (Student.class_name.contains(search))
        )
    
    pagination = query.order_by(Student.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'success': True,
        'data': {
            'students': [s.to_dict() for s in pagination.items],
            'total': pagination.total,
            'pages': pagination.pages,
            'current_page': page
        }
    })

@app.route('/api/students/<student_id>', methods=['GET'])
def get_student_detail(student_id):
    student = Student.query.filter_by(student_id=student_id).first()
    if not student:
        return jsonify({'success': False, 'message': '学生不存在'}), 404
    
    scores = student.scores.order_by(Score.exam_date.desc()).limit(10).all()
    attendances = student.attendances.order_by(Attendance.date.desc()).limit(10).all()
    predictions = student.predictions.order_by(Prediction.prediction_date.desc()).limit(5).all()
    
    return jsonify({
        'success': True,
        'data': {
            'student': student.to_dict(),
            'scores': [s.to_dict() for s in scores],
            'attendances': [a.to_dict() for a in attendances],
            'predictions': [p.to_dict() for p in predictions]
        }
    })

@app.route('/api/students', methods=['POST'])
def add_student():
    data = request.get_json()
    
    if Student.query.filter_by(student_id=data.get('student_id')).first():
        return jsonify({'success': False, 'message': '学号已存在'}), 400
    
    student = Student(
        student_id=data.get('student_id'),
        name=data.get('name'),
        class_name=data.get('class_name'),
        major=data.get('major'),
        grade=data.get('grade')
    )
    
    db.session.add(student)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '学生添加成功',
        'data': student.to_dict()
    })

@app.route('/api/import', methods=['POST'])
def import_data():
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': '没有上传文件'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'message': '没有选择文件'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'success': False, 'message': '不支持的文件格式'}), 400
    
    try:
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        if filename.endswith('.csv'):
            df = pd.read_csv(filepath)
        else:
            df = pd.read_excel(filepath)
        
        imported_count = 0
        for _, row in df.iterrows():
            student_id = str(row.get('student_id', row.get('学号', ''))).strip()
            if not student_id:
                continue
            
            student = Student.query.filter_by(student_id=student_id).first()
            if not student:
                student = Student(
                    student_id=student_id,
                    name=str(row.get('name', row.get('姓名', ''))),
                    class_name=str(row.get('class_name', row.get('班级', ''))),
                    major=str(row.get('major', row.get('专业', ''))),
                    grade=str(row.get('grade', row.get('年级', '')))
                )
                db.session.add(student)
            
            if 'subject' in row.index or '科目' in row.index:
                score = Score(
                    student_id=student_id,
                    subject=str(row.get('subject', row.get('科目', ''))),
                    exam_type=str(row.get('exam_type', row.get('考试类型', '期末'))),
                    score=float(row.get('score', row.get('成绩', 0))) if pd.notna(row.get('score', row.get('成绩'))) else None,
                    semester=str(row.get('semester', row.get('学期', '')))
                )
                db.session.add(score)
        
        db.session.commit()
        imported_count = Student.query.count()
        
        return jsonify({
            'success': True,
            'message': f'成功导入 {imported_count} 条学生数据',
            'data': {'imported_count': imported_count}
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'导入失败: {str(e)}'}), 500

@app.route('/api/train', methods=['POST'])
def train_model():
    try:
        data = request.get_json() or {}
        use_sample = data.get('use_sample', True)
        
        if use_sample:
            df = generate_sample_data(n_samples=1000)
        else:
            students = Student.query.all()
            if not students:
                return jsonify({'success': False, 'message': '没有学生数据，请先导入数据'}), 400
            
            records = []
            for student in students:
                scores = student.scores.all()
                attendances = student.attendances.all()
                
                if scores:
                    avg_score = sum(s.score for s in scores if s.score is not None) / len(scores)
                    fail_count = sum(1 for s in scores if s.score is not None and s.score < 60)
                else:
                    avg_score = 75.0
                    fail_count = 0
                
                if attendances:
                    total_attend = len(attendances)
                    present_count = sum(1 for a in attendances if a.status in ['正常', '出勤', 'present'])
                    attendance_rate = present_count / total_attend if total_attend > 0 else 0.85
                else:
                    attendance_rate = 0.85
                
                records.append({
                    'avg_score': avg_score,
                    'fail_count': fail_count,
                    'attendance_rate': attendance_rate,
                    'homework_submit_rate': data.get('homework_rate', 0.8),
                    'exam_score_trend': data.get('score_trend', 0)
                })
            
            df = pd.DataFrame(records)
            df['risk_level'] = pd.cut(
                df['avg_score'],
                bins=[0, 60, 75, 100],
                labels=[2, 1, 0]
            ).astype(int)
        
        metrics = model.train(
            df,
            test_size=data.get('test_size', 0.2),
            max_depth=data.get('max_depth', 5),
            min_samples_split=data.get('min_samples_split', 5)
        )
        
        tree_path = model.visualize_tree()
        
        return jsonify({
            'success': True,
            'message': '模型训练完成',
            'data': {
                'metrics': metrics,
                'feature_importance': model.get_feature_importance(),
                'tree_structure': model.get_tree_structure()
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'训练失败: {str(e)}'}), 500

@app.route('/api/predict', methods=['POST'])
def predict_risk():
    try:
        data = request.get_json()
        
        if 'features' in data:
            features = data['features']
        else:
            features = {
                'avg_score': data.get('avg_score'),
                'fail_count': data.get('fail_count'),
                'attendance_rate': data.get('attendance_rate'),
                'homework_submit_rate': data.get('homework_submit_rate'),
                'exam_score_trend': data.get('exam_score_trend')
            }
        
        prediction = model.predict(features)
        
        student_id = data.get('student_id')
        if student_id:
            student = Student.query.filter_by(student_id=student_id).first()
            if student:
                pred_record = Prediction(
                    student_id=student_id,
                    risk_level=prediction['risk_level'],
                    risk_probability=prediction['risk_probability'],
                    model_version='1.0'
                )
                db.session.add(pred_record)
                db.session.commit()
                
                feature_importance = model.get_feature_importance()
                for name, value in features.items():
                    if value is not None:
                        pf = PredictionFeature(
                            prediction_id=pred_record.id,
                            feature_name=name,
                            feature_value=float(value) if isinstance(value, (int, float)) else 0,
                            importance=feature_importance.get(name)
                        )
                        db.session.add(pf)
                db.session.commit()
        
        risk_level = prediction['risk_level']
        risk_info = Config.RISK_LEVELS.get(risk_level, Config.RISK_LEVELS[0])
        
        return jsonify({
            'success': True,
            'data': {
                'risk_level': risk_level,
                'risk_name': risk_info['name'],
                'risk_color': risk_info['color'],
                'risk_description': risk_info['description'],
                'risk_probability': prediction['risk_probability'],
                'probabilities': prediction.get('probabilities', {})
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'预测失败: {str(e)}'}), 500

@app.route('/api/predict/batch', methods=['POST'])
def batch_predict():
    try:
        data = request.get_json()
        students_data = data.get('students', [])
        
        if not students_data:
            return jsonify({'success': False, 'message': '没有提供学生数据'}), 400
        
        results = []
        for student_data in students_data:
            features = student_data.get('features', {})
            prediction = model.predict(features)
            
            risk_level = prediction['risk_level']
            risk_info = Config.RISK_LEVELS.get(risk_level, Config.RISK_LEVELS[0])
            
            results.append({
                'student_id': student_data.get('student_id'),
                'name': student_data.get('name'),
                'risk_level': risk_level,
                'risk_name': risk_info['name'],
                'risk_color': risk_info['color'],
                'risk_probability': prediction['risk_probability']
            })
        
        return jsonify({
            'success': True,
            'data': {
                'predictions': results,
                'summary': {
                    'total': len(results),
                    'high_risk': sum(1 for r in results if r['risk_level'] == 2),
                    'medium_risk': sum(1 for r in results if r['risk_level'] == 1),
                    'low_risk': sum(1 for r in results if r['risk_level'] == 0)
                }
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'批量预测失败: {str(e)}'}), 500

@app.route('/api/statistics', methods=['GET'])
def get_statistics():
    try:
        total_students = Student.query.count()
        total_scores = Score.query.count()
        
        predictions = Prediction.query.all()
        risk_counts = {0: 0, 1: 0, 2: 0}
        for p in predictions:
            risk_counts[p.risk_level] = risk_counts.get(p.risk_level, 0) + 1
        
        scores = Score.query.filter(Score.score.isnot(None)).all()
        if scores:
            score_values = [s.score for s in scores]
            avg_score = sum(score_values) / len(score_values)
            max_score = max(score_values)
            min_score = min(score_values)
            fail_count = sum(1 for s in scores if s.score < 60)
            pass_rate = (len(scores) - fail_count) / len(scores) * 100
        else:
            avg_score = max_score = min_score = 0
            fail_count = 0
            pass_rate = 0
        
        model_info = {}
        if model.is_trained or os.path.exists(model.model_path):
            try:
                if not model.is_trained:
                    model.load()
                model_info = {
                    'is_trained': True,
                    'feature_importance': model.get_feature_importance(),
                    'tree_structure': model.get_tree_structure()
                }
            except:
                model_info = {'is_trained': False}
        else:
            model_info = {'is_trained': False}
        
        return jsonify({
            'success': True,
            'data': {
                'students': {
                    'total': total_students,
                    'with_predictions': len(set(p.student_id for p in predictions))
                },
                'scores': {
                    'total': total_scores,
                    'average': avg_score,
                    'max': max_score,
                    'min': min_score,
                    'fail_count': fail_count,
                    'pass_rate': pass_rate
                },
                'risk_distribution': {
                    'low': {'count': risk_counts[0], 'info': Config.RISK_LEVELS[0]},
                    'medium': {'count': risk_counts[1], 'info': Config.RISK_LEVELS[1]},
                    'high': {'count': risk_counts[2], 'info': Config.RISK_LEVELS[2]}
                },
                'model': model_info
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/export/risk', methods=['GET'])
def export_risk_students():
    try:
        risk_level = request.args.get('level', type=int)
        format_type = request.args.get('format', 'excel')
        
        query = Prediction.query
        if risk_level is not None:
            query = query.filter_by(risk_level=risk_level)
        
        predictions = query.order_by(Prediction.risk_level.desc()).all()
        
        data = []
        for p in predictions:
            student = Student.query.filter_by(student_id=p.student_id).first()
            risk_info = Config.RISK_LEVELS.get(p.risk_level, Config.RISK_LEVELS[0])
            data.append({
                '学号': p.student_id,
                '姓名': student.name if student else '',
                '班级': student.class_name if student else '',
                '风险等级': risk_info['name'],
                '风险概率': f"{p.risk_probability:.2%}" if p.risk_probability else '-',
                '预测时间': p.prediction_date.strftime('%Y-%m-%d %H:%M') if p.prediction_date else ''
            })
        
        df = pd.DataFrame(data)
        
        output = io.BytesIO()
        if format_type == 'csv':
            df.to_csv(output, index=False, encoding='utf-8-sig')
            mimetype = 'text/csv'
            filename = 'risk_students.csv'
        else:
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='预警学生名单')
            mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            filename = 'risk_students.xlsx'
        
        output.seek(0)
        
        return send_file(
            output,
            mimetype=mimetype,
            as_attachment=True,
            download_name=filename
        )
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/model/info', methods=['GET'])
def get_model_info():
    try:
        if not model.is_trained:
            if os.path.exists(model.model_path):
                model.load()
            else:
                return jsonify({
                    'success': True,
                    'data': {'is_trained': False}
                })
        
        return jsonify({
            'success': True,
            'data': {
                'is_trained': True,
                'metrics': model.metrics if model.metrics else {},
                'feature_importance': model.get_feature_importance(),
                'tree_structure': model.get_tree_structure(),
                'tree_text': model.get_tree_structure(as_text=True)
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

def init_db():
    with app.app_context():
        db.create_all()
        print("数据库初始化完成")

if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
