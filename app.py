import os
import pandas as pd
import numpy as np
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
from config import Config
from models.database import db, Student, Score, Attendance, Prediction, PredictionFeature
from models.database import Course, Prerequisite, GPATrend, ScoreAlert, ChainAlert, ComprehensiveAlert
from models.decision_tree import AcademicWarningModel, generate_sample_data
from models.advanced_analysis import GPATrendAnalyzer, ScoreDropAnalyzer, PrerequisiteDependencyAnalyzer
from models.advanced_analysis import ComprehensiveRiskCalculator, AdvancedEarlyWarningSystem
import io
import json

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

@app.route('/api/courses', methods=['GET', 'POST'])
def manage_courses():
    if request.method == 'GET':
        courses = Course.query.all()
        return jsonify({
            'success': True,
            'data': [c.to_dict() for c in courses]
        })
    else:
        data = request.get_json()
        
        if Course.query.filter_by(course_code=data.get('course_code')).first():
            return jsonify({'success': False, 'message': '课程代码已存在'}), 400
        
        course = Course(
            course_code=data.get('course_code'),
            course_name=data.get('course_name'),
            credits=data.get('credits', 1.0),
            course_type=data.get('course_type'),
            department=data.get('department'),
            description=data.get('description')
        )
        
        db.session.add(course)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '课程添加成功',
            'data': course.to_dict()
        })

@app.route('/api/prerequisites', methods=['GET', 'POST'])
def manage_prerequisites():
    if request.method == 'GET':
        prereqs = Prerequisite.query.all()
        result = []
        for p in prereqs:
            course = Course.query.get(p.course_id)
            prereq_course = Course.query.get(p.prerequisite_id)
            result.append({
                **p.to_dict(),
                'course_code': course.course_code if course else None,
                'course_name': course.course_name if course else None,
                'prerequisite_code': prereq_course.course_code if prereq_course else None,
                'prerequisite_name': prereq_course.course_name if prereq_course else None
            })
        return jsonify({'success': True, 'data': result})
    else:
        data = request.get_json()
        
        course = Course.query.filter_by(course_code=data.get('course_code')).first()
        prereq_course = Course.query.filter_by(course_code=data.get('prerequisite_code')).first()
        
        if not course or not prereq_course:
            return jsonify({'success': False, 'message': '课程不存在'}), 400
        
        existing = Prerequisite.query.filter_by(
            course_id=course.id,
            prerequisite_id=prereq_course.id
        ).first()
        
        if existing:
            return jsonify({'success': False, 'message': '先修课关系已存在'}), 400
        
        prereq = Prerequisite(
            course_id=course.id,
            prerequisite_id=prereq_course.id,
            min_grade=data.get('min_grade', 60.0),
            dependency_level=data.get('dependency_level', 'strong')
        )
        
        db.session.add(prereq)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '先修课关系添加成功',
            'data': prereq.to_dict()
        })

@app.route('/api/gpa-trend/<student_id>', methods=['GET', 'POST'])
def manage_gpa_trend(student_id):
    if request.method == 'GET':
        student = Student.query.filter_by(student_id=student_id).first()
        if not student:
            return jsonify({'success': False, 'message': '学生不存在'}), 404
        
        gpa_records = GPATrend.query.filter_by(student_id=student_id).order_by(GPATrend.semester).all()
        
        analyzer = GPATrendAnalyzer()
        analysis = analyzer.analyze_student_trend([g.to_dict() for g in gpa_records])
        
        return jsonify({
            'success': True,
            'data': {
                'gpa_records': [g.to_dict() for g in gpa_records],
                'analysis': analysis
            }
        })
    else:
        data = request.get_json()
        
        student = Student.query.filter_by(student_id=student_id).first()
        if not student:
            return jsonify({'success': False, 'message': '学生不存在'}), 404
        
        gpa = GPATrend(
            student_id=student_id,
            semester=data.get('semester'),
            gpa=data.get('gpa'),
            gpa_100=data.get('gpa_100'),
            total_credits=data.get('total_credits', 0),
            earned_credits=data.get('earned_credits', 0)
        )
        
        db.session.add(gpa)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'GPA记录添加成功',
            'data': gpa.to_dict()
        })

@app.route('/api/analyze/gpa-trend/<student_id>', methods=['POST'])
def analyze_gpa_trend(student_id):
    try:
        student = Student.query.filter_by(student_id=student_id).first()
        if not student:
            return jsonify({'success': False, 'message': '学生不存在'}), 404
        
        data = request.get_json() or {}
        gpa_records = data.get('gpa_records', [])
        
        if not gpa_records:
            db_records = GPATrend.query.filter_by(student_id=student_id).order_by(GPATrend.semester).all()
            gpa_records = [g.to_dict() for g in db_records]
        
        analyzer = GPATrendAnalyzer()
        analysis = analyzer.analyze_student_trend(gpa_records)
        
        if analysis['has_warning']:
            for warning in analysis['warnings']:
                existing = GPATrend.query.filter_by(
                    student_id=student_id,
                    semester=warning.get('semester', '')
                ).first()
                
                if existing:
                    existing.is_warning = True
                    existing.warning_level = analysis['warning_level']
                    existing.trend_change = warning.get('drop_amount', 0)
                    db.session.commit()
        
        return jsonify({
            'success': True,
            'data': analysis
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/analyze/score-drop', methods=['POST'])
def analyze_score_drop():
    try:
        data = request.get_json()
        
        student_id = data.get('student_id')
        scores = data.get('scores', [])
        class_stats = data.get('class_stats', {})
        
        analyzer = ScoreDropAnalyzer()
        analysis = analyzer.analyze_student_scores(scores, class_stats)
        
        if analysis['has_alerts'] and student_id:
            for alert in analysis['alerts']:
                score_alert = ScoreAlert(
                    student_id=student_id,
                    subject=alert.get('subject', ''),
                    alert_type=alert.get('alert_type', ''),
                    alert_description=alert.get('alert_description', ''),
                    current_score=alert.get('current_score'),
                    previous_score=alert.get('previous_score'),
                    score_drop=alert.get('score_drop'),
                    drop_percentage=alert.get('drop_percentage'),
                    comparison_type=alert.get('comparison_type', ''),
                    severity=alert.get('severity', 1)
                )
                db.session.add(score_alert)
            db.session.commit()
        
        return jsonify({
            'success': True,
            'data': analysis
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/analyze/prerequisite-chain', methods=['POST'])
def analyze_prerequisite_chain():
    try:
        data = request.get_json()
        
        student_id = data.get('student_id')
        student_scores = data.get('scores', [])
        prerequisites = data.get('prerequisites', [])
        courses = data.get('courses', [])
        target_course = data.get('target_course')
        
        if not prerequisites:
            db_prereqs = Prerequisite.query.all()
            prerequisites = []
            for p in db_prereqs:
                course = Course.query.get(p.course_id)
                prereq_course = Course.query.get(p.prerequisite_id)
                prerequisites.append({
                    'course_code': course.course_code if course else '',
                    'prerequisite_code': prereq_course.course_code if prereq_course else '',
                    'min_grade': p.min_grade,
                    'dependency_level': p.dependency_level
                })
        
        analyzer = PrerequisiteDependencyAnalyzer()
        analyzer.build_graph(prerequisites, courses)
        
        analysis = analyzer.analyze_student_prerequisites(
            student_id or '',
            student_scores,
            target_course
        )
        
        if analysis['has_chain_risk'] and student_id:
            for alert in analysis['chain_alerts']:
                chain_alert = ChainAlert(
                    student_id=student_id,
                    root_course=alert.get('root_course', ''),
                    root_course_score=alert.get('root_course_score'),
                    affected_course=alert.get('affected_course', ''),
                    affected_course_score=alert.get('affected_course_score'),
                    dependency_chain=alert.get('dependency_chain', ''),
                    chain_length=alert.get('chain_length', 0),
                    risk_estimate=alert.get('risk_estimate'),
                    intervention_suggestion=alert.get('intervention_suggestion', '')
                )
                db.session.add(chain_alert)
            db.session.commit()
        
        return jsonify({
            'success': True,
            'data': analysis
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/analyze/comprehensive', methods=['POST'])
def analyze_comprehensive_risk():
    try:
        data = request.get_json()
        
        student_data = data.get('student', {})
        gpa_records = data.get('gpa_records', [])
        score_records = data.get('score_records', [])
        class_stats = data.get('class_stats', {})
        prerequisites = data.get('prerequisites', [])
        courses = data.get('courses', [])
        decision_tree_result = data.get('decision_tree_result')
        weights = data.get('weights')
        
        student_id = student_data.get('student_id')
        
        gpa_analyzer = GPATrendAnalyzer()
        gpa_result = gpa_analyzer.analyze_student_trend(gpa_records)
        
        drop_analyzer = ScoreDropAnalyzer()
        drop_result = drop_analyzer.analyze_student_scores(score_records, class_stats)
        
        prereq_analyzer = PrerequisiteDependencyAnalyzer()
        if prerequisites:
            prereq_analyzer.build_graph(prerequisites, courses)
        chain_result = prereq_analyzer.analyze_student_prerequisites(
            student_id or '', score_records
        )
        
        risk_calculator = ComprehensiveRiskCalculator(weights) if weights else ComprehensiveRiskCalculator()
        
        dt_risk = decision_tree_result.get('risk_level') if decision_tree_result else None
        dt_prob = decision_tree_result.get('risk_probability') if decision_tree_result else None
        
        comprehensive_result = risk_calculator.calculate(
            gpa_trend_score=gpa_result.get('gpa_trend_score', 0),
            score_drop_score=drop_result.get('drop_score', 0),
            chain_risk_score=chain_result.get('chain_risk_score', 0),
            decision_tree_risk=dt_risk,
            decision_tree_prob=dt_prob
        )
        
        if student_id:
            existing = ComprehensiveAlert.query.filter_by(
                student_id=student_id
            ).order_by(ComprehensiveAlert.created_at.desc()).first()
            
            if existing and (datetime.utcnow() - existing.created_at).total_seconds() < 3600:
                pass
            else:
                comp_alert = ComprehensiveAlert(
                    student_id=student_id,
                    comprehensive_risk_score=comprehensive_result['comprehensive_risk_score'],
                    risk_level=comprehensive_result['risk_level'],
                    gpa_trend_score=gpa_result.get('gpa_trend_score', 0),
                    score_drop_score=drop_result.get('drop_score', 0),
                    chain_risk_score=chain_result.get('chain_risk_score', 0),
                    decision_tree_risk=dt_risk,
                    decision_tree_probability=dt_prob,
                    intervention_priority=comprehensive_result['intervention_priority'],
                    intervention_suggestions=json.dumps(comprehensive_result['intervention_suggestions'], ensure_ascii=False)
                )
                db.session.add(comp_alert)
                db.session.commit()
        
        all_warnings = []
        all_warnings.extend(gpa_result.get('warnings', []))
        all_warnings.extend(drop_result.get('alerts', []))
        all_warnings.extend(chain_result.get('chain_alerts', []))
        
        return jsonify({
            'success': True,
            'data': {
                'comprehensive_risk': comprehensive_result,
                'gpa_analysis': gpa_result,
                'score_drop_analysis': drop_result,
                'chain_risk_analysis': chain_result,
                'all_warnings': all_warnings,
                'analysis_timestamp': datetime.now().isoformat()
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/alerts/active', methods=['GET'])
def get_active_alerts():
    try:
        student_id = request.args.get('student_id')
        alert_type = request.args.get('type')
        
        query = ScoreAlert.query.filter_by(is_resolved=False)
        
        if student_id:
            query = query.filter_by(student_id=student_id)
        if alert_type:
            query = query.filter_by(alert_type=alert_type)
        
        score_alerts = query.order_by(ScoreAlert.severity.desc()).all()
        
        chain_alerts = ChainAlert.query.filter_by(is_resolved=False)
        if student_id:
            chain_alerts = chain_alerts.filter_by(student_id=student_id)
        chain_alerts = chain_alerts.all()
        
        comp_alerts = ComprehensiveAlert.query.filter_by(is_acknowledged=False)
        if student_id:
            comp_alerts = comp_alerts.filter_by(student_id=student_id)
        comp_alerts = comp_alerts.order_by(ComprehensiveAlert.risk_level.desc()).all()
        
        return jsonify({
            'success': True,
            'data': {
                'score_alerts': [a.to_dict() for a in score_alerts],
                'chain_alerts': [a.to_dict() for a in chain_alerts],
                'comprehensive_alerts': [a.to_dict() for a in comp_alerts],
                'summary': {
                    'total_score_alerts': len(score_alerts),
                    'total_chain_alerts': len(chain_alerts),
                    'total_comp_alerts': len(comp_alerts),
                    'high_severity': sum(1 for a in score_alerts if a.severity >= 2)
                }
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/alerts/resolve/<int:alert_id>', methods=['POST'])
def resolve_alert(alert_id):
    try:
        data = request.get_json() or {}
        alert_type = data.get('alert_type', 'score')
        
        alert = None
        if alert_type == 'score':
            alert = ScoreAlert.query.get(alert_id)
        elif alert_type == 'chain':
            alert = ChainAlert.query.get(alert_id)
        elif alert_type == 'comprehensive':
            alert = ComprehensiveAlert.query.get(alert_id)
        
        if not alert:
            return jsonify({'success': False, 'message': '预警记录不存在'}), 404
        
        if hasattr(alert, 'is_resolved'):
            alert.is_resolved = True
            alert.resolved_at = datetime.utcnow()
        else:
            alert.is_acknowledged = True
            alert.acknowledged_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '预警已处理'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/dependency-graph', methods=['GET'])
def get_dependency_graph():
    try:
        courses = Course.query.all()
        prerequisites = Prerequisite.query.all()
        
        nodes = []
        links = []
        
        for course in courses:
            nodes.append({
                'id': course.course_code,
                'name': course.course_name,
                'credits': course.credits,
                'category': course.course_type or 'general'
            })
        
        for prereq in prerequisites:
            course = Course.query.get(prereq.course_id)
            prereq_course = Course.query.get(prereq.prerequisite_id)
            
            if course and prereq_course:
                links.append({
                    'source': prereq_course.course_code,
                    'target': course.course_code,
                    'min_grade': prereq.min_grade,
                    'dependency_level': prereq.dependency_level
                })
        
        return jsonify({
            'success': True,
            'data': {
                'nodes': nodes,
                'links': links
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
