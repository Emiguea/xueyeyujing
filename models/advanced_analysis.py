import pandas as pd
import numpy as np
from datetime import datetime
from typing import List, Dict, Tuple, Optional
from collections import defaultdict
import json

class GPATrendAnalyzer:
    """
    GPA滑动趋势追踪分析器
    功能：连续两学期下降超0.5标红预警
    """
    
    GPA_DROP_THRESHOLD = 0.5
    CONSECUTIVE_DROP_THRESHOLD = 2
    
    def __init__(self):
        self.gpa_scale = [
            (4.0, 3.7, 90, 100),
            (3.7, 3.3, 85, 90),
            (3.3, 3.0, 82, 85),
            (3.0, 2.7, 78, 82),
            (2.7, 2.3, 75, 78),
            (2.3, 2.0, 72, 75),
            (2.0, 1.7, 68, 72),
            (1.7, 1.3, 65, 68),
            (1.3, 1.0, 62, 65),
            (1.0, 0.0, 60, 62),
        ]
    
    def gpa_to_100(self, gpa: float) -> float:
        if gpa >= 4.0:
            return 100.0
        if gpa < 0.0:
            return 0.0
        
        for gpa_high, gpa_low, score_low, score_high in self.gpa_scale:
            if gpa_low <= gpa < gpa_high:
                gpa_span = gpa_high - gpa_low
                score_span = score_high - score_low
                if gpa_span == 0:
                    return score_low
                ratio = (gpa - gpa_low) / gpa_span
                return score_low + score_span * ratio
        
        return 0.0
    
    def analyze_student_trend(self, gpa_records: List[Dict]) -> Dict:
        if not gpa_records:
            return {'has_warning': False, 'warnings': [], 'trend_data': []}
        
        sorted_records = sorted(gpa_records, key=lambda x: x.get('semester', ''))
        
        trend_data = []
        warnings = []
        
        for i, record in enumerate(sorted_records):
            current_gpa = record.get('gpa', 0)
            current_gpa_100 = self.gpa_to_100(current_gpa)
            
            trend_change = 0
            trend_direction = 'stable'
            
            if i > 0:
                previous_gpa = sorted_records[i-1].get('gpa', 0)
                trend_change = current_gpa - previous_gpa
                
                if trend_change > 0.1:
                    trend_direction = 'rising'
                elif trend_change < -0.1:
                    trend_direction = 'falling'
                
                if trend_change <= -self.GPA_DROP_THRESHOLD:
                    warnings.append({
                        'type': 'single_semester_drop',
                        'semester': record.get('semester'),
                        'previous_gpa': previous_gpa,
                        'current_gpa': current_gpa,
                        'drop_amount': abs(trend_change),
                        'severity': self._calculate_drop_severity(abs(trend_change)),
                        'message': f"学期 {record.get('semester')} GPA从 {previous_gpa:.2f} 下降到 {current_gpa:.2f}，下降幅度 {abs(trend_change):.2f}"
                    })
            
            trend_data.append({
                'semester': record.get('semester'),
                'gpa': current_gpa,
                'gpa_100': current_gpa_100,
                'trend_change': trend_change,
                'trend_direction': trend_direction
            })
        
        consecutive_warnings = self._check_consecutive_drops(sorted_records)
        warnings.extend(consecutive_warnings)
        
        has_warning = len(warnings) > 0
        warning_level = self._calculate_warning_level(warnings)
        
        return {
            'has_warning': has_warning,
            'warning_level': warning_level,
            'warnings': warnings,
            'trend_data': trend_data,
            'current_gpa': sorted_records[-1].get('gpa', 0) if sorted_records else 0,
            'gpa_trend_score': self._calculate_trend_score(trend_data, warnings)
        }
    
    def _check_consecutive_drops(self, sorted_records: List[Dict]) -> List[Dict]:
        warnings = []
        
        for i in range(len(sorted_records) - self.CONSECUTIVE_DROP_THRESHOLD + 1):
            consecutive_drop = 0
            drop_details = []
            
            for j in range(self.CONSECUTIVE_DROP_THRESHOLD):
                if i + j + 1 < len(sorted_records):
                    current_gpa = sorted_records[i + j + 1].get('gpa', 0)
                    prev_gpa = sorted_records[i + j].get('gpa', 0)
                    drop = prev_gpa - current_gpa
                    
                    if drop > 0:
                        consecutive_drop += drop
                        drop_details.append({
                            'from_semester': sorted_records[i + j].get('semester'),
                            'to_semester': sorted_records[i + j + 1].get('semester'),
                            'drop_amount': drop
                        })
            
            if consecutive_drop >= self.GPA_DROP_THRESHOLD:
                warnings.append({
                    'type': 'consecutive_drop',
                    'start_semester': sorted_records[i].get('semester'),
                    'end_semester': sorted_records[i + self.CONSECUTIVE_DROP_THRESHOLD - 1].get('semester'),
                    'total_drop': consecutive_drop,
                    'drop_details': drop_details,
                    'severity': 3 if consecutive_drop >= 1.0 else 2,
                    'message': f"连续 {self.CONSECUTIVE_DROP_THRESHOLD} 学期GPA累计下降 {consecutive_drop:.2f}，触发红色预警！"
                })
        
        return warnings
    
    def _calculate_drop_severity(self, drop_amount: float) -> int:
        if drop_amount >= 1.0:
            return 3
        elif drop_amount >= 0.7:
            return 2
        elif drop_amount >= 0.5:
            return 1
        return 0
    
    def _calculate_warning_level(self, warnings: List[Dict]) -> int:
        if not warnings:
            return 0
        
        max_severity = max(w.get('severity', 0) for w in warnings)
        count_high = sum(1 for w in warnings if w.get('severity', 0) >= 2)
        
        if count_high >= 2 or max_severity >= 3:
            return 3
        elif count_high >= 1 or max_severity >= 2:
            return 2
        else:
            return 1
    
    def _calculate_trend_score(self, trend_data: List[Dict], warnings: List[Dict]) -> float:
        if not trend_data:
            return 0.0
        
        current_gpa = trend_data[-1].get('gpa', 0)
        recent_drops = sum(1 for t in trend_data[-3:] if t.get('trend_direction') == 'falling')
        
        base_score = (4.0 - current_gpa) / 4.0 * 50
        drop_penalty = recent_drops * 15
        warning_penalty = sum(w.get('severity', 0) * 10 for w in warnings)
        
        total_score = min(100, base_score + drop_penalty + warning_penalty)
        
        return round(total_score, 2)


class ScoreDropAnalyzer:
    """
    单科断崖检测分析器
    功能：纵向/横向/跨档跃迁检测
    """
    
    VERTICAL_DROP_THRESHOLD = 20
    HORIZONTAL_DROP_THRESHOLD = 15
    GRADE_JUMP_THRESHOLD = 2
    
    GRADE_BANDS = {
        'excellent': (90, 100, '优秀'),
        'good': (80, 89, '良好'),
        'medium': (70, 79, '中等'),
        'pass': (60, 69, '及格'),
        'fail': (0, 59, '不及格')
    }
    
    def __init__(self):
        self.band_order = ['excellent', 'good', 'medium', 'pass', 'fail']
    
    def get_grade_band(self, score: float) -> Tuple[str, str]:
        for band, (low, high, name) in self.GRADE_BANDS.items():
            if low <= score <= high:
                return band, name
        return 'fail', '不及格'
    
    def get_band_level(self, band: str) -> int:
        return self.band_order.index(band) if band in self.band_order else 4
    
    def analyze_vertical_comparison(self, current_score: float, previous_scores: List[float], 
                                     subject: str = '') -> Optional[Dict]:
        if not previous_scores:
            return None
        
        avg_previous = np.mean(previous_scores)
        drop_amount = avg_previous - current_score
        
        if drop_amount >= self.VERTICAL_DROP_THRESHOLD:
            band_current, _ = self.get_grade_band(current_score)
            band_previous, _ = self.get_grade_band(avg_previous)
            band_jump = self.get_band_level(band_current) - self.get_band_level(band_previous)
            
            severity = 3 if drop_amount >= 30 else (2 if drop_amount >= 25 else 1)
            
            return {
                'alert_type': 'vertical_drop',
                'comparison_type': '纵向对比',
                'subject': subject,
                'current_score': current_score,
                'previous_avg': round(avg_previous, 1),
                'score_drop': round(drop_amount, 1),
                'drop_percentage': round(drop_amount / avg_previous * 100, 1) if avg_previous > 0 else 0,
                'band_jump': band_jump,
                'severity': severity,
                'alert_description': f"{subject} 成绩纵向对比下降 {drop_amount:.1f} 分，从平均 {avg_previous:.1f} 分降至 {current_score} 分"
            }
        return None
    
    def analyze_horizontal_comparison(self, score: float, class_avg: float, class_std: float,
                                       subject: str = '') -> Optional[Dict]:
        if class_std == 0:
            return None
        
        deviation = score - class_avg
        z_score = deviation / class_std
        
        if deviation <= -self.HORIZONTAL_DROP_THRESHOLD or z_score <= -2:
            severity = 3 if z_score <= -3 else (2 if z_score <= -2 else 1)
            
            return {
                'alert_type': 'horizontal_drop',
                'comparison_type': '横向对比',
                'subject': subject,
                'current_score': score,
                'class_avg': round(class_avg, 1),
                'class_std': round(class_std, 1),
                'score_drop': round(-deviation, 1),
                'z_score': round(z_score, 2),
                'severity': severity,
                'alert_description': f"{subject} 成绩低于班级平均 {abs(deviation):.1f} 分，Z分数为 {z_score:.2f}"
            }
        return None
    
    def analyze_grade_jump(self, current_score: float, previous_score: float, 
                            subject: str = '') -> Optional[Dict]:
        band_current, name_current = self.get_grade_band(current_score)
        band_previous, name_previous = self.get_grade_band(previous_score)
        
        level_current = self.get_band_level(band_current)
        level_previous = self.get_band_level(band_previous)
        
        jump = level_current - level_previous
        
        if jump >= self.GRADE_JUMP_THRESHOLD:
            severity = 3 if jump >= 3 else 2
            
            return {
                'alert_type': 'grade_jump',
                'comparison_type': '跨档跃迁',
                'subject': subject,
                'current_score': current_score,
                'previous_score': previous_score,
                'score_drop': round(previous_score - current_score, 1),
                'from_band': name_previous,
                'to_band': name_current,
                'band_jump': jump,
                'severity': severity,
                'alert_description': f"{subject} 成绩从 {name_previous} ({previous_score}分) 跃迁至 {name_current} ({current_score}分)，跨 {jump} 个档次"
            }
        return None
    
    def analyze_student_scores(self, scores: List[Dict], class_stats: Dict = None) -> Dict:
        alerts = []
        
        for score_record in scores:
            subject = score_record.get('subject', '')
            current_score = score_record.get('score', 0)
            
            if 'previous_scores' in score_record and score_record['previous_scores']:
                alert = self.analyze_vertical_comparison(
                    current_score, 
                    score_record['previous_scores'],
                    subject
                )
                if alert:
                    alerts.append(alert)
            
            if 'previous_score' in score_record and score_record['previous_score']:
                alert = self.analyze_grade_jump(
                    current_score,
                    score_record['previous_score'],
                    subject
                )
                if alert:
                    alerts.append(alert)
            
            if class_stats and subject in class_stats:
                stats = class_stats[subject]
                alert = self.analyze_horizontal_comparison(
                    current_score,
                    stats.get('avg', 0),
                    stats.get('std', 0),
                    subject
                )
                if alert:
                    alerts.append(alert)
        
        alerts = self._deduplicate_alerts(alerts)
        
        return {
            'has_alerts': len(alerts) > 0,
            'alerts': alerts,
            'total_severity': sum(a.get('severity', 0) for a in alerts),
            'drop_score': self._calculate_drop_score(alerts)
        }
    
    def _deduplicate_alerts(self, alerts: List[Dict]) -> List[Dict]:
        if not alerts:
            return alerts
        
        keyed_alerts = defaultdict(list)
        for alert in alerts:
            key = (alert.get('subject', ''), alert.get('alert_type', ''))
            keyed_alerts[key].append(alert)
        
        deduplicated = []
        for key, alert_list in keyed_alerts.items():
            if len(alert_list) == 1:
                deduplicated.append(alert_list[0])
            else:
                alert_list.sort(key=lambda x: x.get('severity', 0), reverse=True)
                deduplicated.append(alert_list[0])
        
        return deduplicated
    
    def _calculate_drop_score(self, alerts: List[Dict]) -> float:
        if not alerts:
            return 0.0
        
        total_score = 0
        for alert in alerts:
            severity = alert.get('severity', 0)
            drop = alert.get('score_drop', 0)
            
            base = severity * 20
            drop_factor = min(drop / 10, 3) * 10
            
            total_score += base + drop_factor
        
        return min(100, round(total_score, 2))


class PrerequisiteDependencyAnalyzer:
    """
    先修课依赖图谱分析器
    功能：构建先修课依赖图谱，实现连锁预警
    """
    
    def __init__(self):
        self.dependency_graph = defaultdict(list)
        self.reverse_graph = defaultdict(list)
        self.course_info = {}
    
    def build_graph(self, prerequisites: List[Dict], courses: List[Dict] = None):
        for course in courses or []:
            self.course_info[course['course_code']] = course
        
        for prereq in prerequisites:
            course_id = prereq.get('course_id') or prereq.get('course_code', '')
            prerequisite_id = prereq.get('prerequisite_id') or prereq.get('prerequisite_code', '')
            
            self.dependency_graph[course_id].append({
                'prerequisite': prerequisite_id,
                'min_grade': prereq.get('min_grade', 60.0),
                'dependency_level': prereq.get('dependency_level', 'strong')
            })
            
            self.reverse_graph[prerequisite_id].append({
                'dependent': course_id,
                'min_grade': prereq.get('min_grade', 60.0),
                'dependency_level': prereq.get('dependency_level', 'strong')
            })
    
    def get_prerequisite_chain(self, course_code: str) -> List[str]:
        chain = []
        visited = set()
        
        def dfs(course):
            if course in visited:
                return
            visited.add(course)
            
            for prereq in self.dependency_graph[course]:
                prereq_code = prereq['prerequisite']
                chain.append(prereq_code)
                dfs(prereq_code)
        
        dfs(course_code)
        return list(dict.fromkeys(chain))
    
    def get_dependent_courses(self, prerequisite_code: str) -> List[str]:
        dependents = []
        visited = set()
        
        def dfs(prereq):
            if prereq in visited:
                return
            visited.add(prereq)
            
            for dep in self.reverse_graph[prereq]:
                dep_code = dep['dependent']
                dependents.append(dep_code)
                dfs(dep_code)
        
        dfs(prerequisite_code)
        return list(dict.fromkeys(dependents))
    
    def analyze_student_prerequisites(self, student_id: str, student_scores: List[Dict], 
                                        target_course: str = None) -> Dict:
        chain_alerts = []
        risk_estimate = 0
        
        scores_by_course = {s.get('subject', s.get('course_code', '')): s.get('score', 0) 
                           for s in student_scores}
        
        courses_to_check = [target_course] if target_course else list(self.dependency_graph.keys())
        
        for course in courses_to_check:
            prerequisites = self.dependency_graph.get(course, [])
            
            for prereq in prerequisites:
                prereq_code = prereq['prerequisite']
                min_grade = prereq['min_grade']
                dep_level = prereq['dependency_level']
                
                actual_score = scores_by_course.get(prereq_code, 0)
                
                if actual_score < min_grade:
                    dependents = self.get_dependent_courses(prereq_code)
                    chain_length = len(dependents)
                    
                    risk_factor = {
                        'strong': 1.5,
                        'medium': 1.0,
                        'weak': 0.5
                    }.get(dep_level, 1.0)
                    
                    gap = min_grade - actual_score
                    course_risk = min(100, (gap / min_grade * 100) * risk_factor)
                    risk_estimate = max(risk_estimate, course_risk)
                    
                    suggestion = self._generate_intervention_suggestion(
                        prereq_code, course, actual_score, min_grade, dep_level
                    )
                    
                    chain_alerts.append({
                        'root_course': prereq_code,
                        'root_course_score': actual_score,
                        'affected_course': course,
                        'affected_course_score': scores_by_course.get(course),
                        'min_required_grade': min_grade,
                        'dependency_level': dep_level,
                        'dependency_chain': ' → '.join([prereq_code] + dependents),
                        'chain_length': chain_length,
                        'risk_estimate': round(course_risk, 2),
                        'intervention_suggestion': suggestion,
                        'severity': 3 if gap > 20 else (2 if gap > 10 else 1)
                    })
        
        return {
            'has_chain_risk': len(chain_alerts) > 0,
            'chain_alerts': chain_alerts,
            'total_risk_estimate': round(risk_estimate, 2),
            'chain_risk_score': self._calculate_chain_score(chain_alerts)
        }
    
    def _generate_intervention_suggestion(self, root_course: str, affected_course: str,
                                            actual_score: float, min_grade: float,
                                            dependency_level: str) -> str:
        course_name = self.course_info.get(root_course, {}).get('course_name', root_course)
        affected_name = self.course_info.get(affected_course, {}).get('course_name', affected_course)
        
        suggestions = []
        
        if dependency_level == 'strong':
            suggestions.append(f"由于 {course_name}({actual_score}分) 成绩低于最低要求 {min_grade}分，")
            suggestions.append(f"将严重影响后续 {affected_name} 的学习。")
            suggestions.append("建议：")
            suggestions.append(f"1. 优先安排 {course_name} 的补习和重修")
            suggestions.append("2. 指派学习导师进行针对性辅导")
            suggestions.append("3. 考虑为该生制定个性化学习计划")
        elif dependency_level == 'medium':
            suggestions.append(f"{course_name} 成绩偏低({actual_score}分)，")
            suggestions.append(f"可能对 {affected_name} 造成一定影响。")
            suggestions.append("建议：")
            suggestions.append(f"1. 关注该生 {course_name} 知识薄弱点")
            suggestions.append("2. 推荐参加学习小组或答疑辅导")
        else:
            suggestions.append(f"{course_name} 基础有待加强，")
            suggestions.append(f"建议提前预习 {affected_name} 相关内容。")
        
        return ' '.join(suggestions)
    
    def _calculate_chain_score(self, chain_alerts: List[Dict]) -> float:
        if not chain_alerts:
            return 0.0
        
        total_score = 0
        for alert in chain_alerts:
            severity = alert.get('severity', 0)
            chain_length = alert.get('chain_length', 0)
            risk = alert.get('risk_estimate', 0)
            
            base = severity * 15
            chain_factor = chain_length * 5
            risk_factor = risk / 2
            
            total_score += base + chain_factor + risk_factor
        
        return min(100, round(total_score, 2))


class ComprehensiveRiskCalculator:
    """
    综合风险分计算器
    功能：将三类指标加权融合为综合风险分
    """
    
    DEFAULT_WEIGHTS = {
        'gpa_trend': 0.35,
        'score_drop': 0.35,
        'chain_risk': 0.30
    }
    
    RISK_LEVELS = {
        0: {'name': '低风险', 'color': '#52c41a', 'min_score': 0, 'max_score': 30},
        1: {'name': '中风险', 'color': '#faad14', 'min_score': 30, 'max_score': 60},
        2: {'name': '高风险', 'color': '#ff4d4f', 'min_score': 60, 'max_score': 80},
        3: {'name': '极高风险', 'color': '#cf1322', 'min_score': 80, 'max_score': 100}
    }
    
    def __init__(self, weights: Dict = None):
        self.weights = weights or self.DEFAULT_WEIGHTS
    
    def calculate(self, gpa_trend_score: float = 0,
                  score_drop_score: float = 0,
                  chain_risk_score: float = 0,
                  decision_tree_risk: int = None,
                  decision_tree_prob: float = None) -> Dict:
        
        weighted_gpa = gpa_trend_score * self.weights['gpa_trend']
        weighted_drop = score_drop_score * self.weights['score_drop']
        weighted_chain = chain_risk_score * self.weights['chain_risk']
        
        base_score = weighted_gpa + weighted_drop + weighted_chain
        
        if decision_tree_risk is not None and decision_tree_prob is not None:
            dt_factor = decision_tree_risk * decision_tree_prob * 10
            final_score = min(100, base_score + dt_factor * 0.2)
        else:
            final_score = min(100, base_score)
        
        risk_level = self._determine_risk_level(final_score)
        
        intervention_priority = self._determine_intervention_priority(risk_level, final_score)
        
        suggestions = self._generate_intervention_suggestions(
            risk_level, final_score,
            gpa_trend_score, score_drop_score, chain_risk_score
        )
        
        return {
            'comprehensive_risk_score': round(final_score, 2),
            'risk_level': risk_level,
            'risk_info': self.RISK_LEVELS[risk_level],
            'component_scores': {
                'gpa_trend': {
                    'raw': round(gpa_trend_score, 2),
                    'weighted': round(weighted_gpa, 2),
                    'weight': self.weights['gpa_trend']
                },
                'score_drop': {
                    'raw': round(score_drop_score, 2),
                    'weighted': round(weighted_drop, 2),
                    'weight': self.weights['score_drop']
                },
                'chain_risk': {
                    'raw': round(chain_risk_score, 2),
                    'weighted': round(weighted_chain, 2),
                    'weight': self.weights['chain_risk']
                }
            },
            'intervention_priority': intervention_priority,
            'intervention_suggestions': suggestions
        }
    
    def _determine_risk_level(self, score: float) -> int:
        for level, info in sorted(self.RISK_LEVELS.items(), key=lambda x: -x[0]):
            if score >= info['min_score']:
                return level
        return 0
    
    def _determine_intervention_priority(self, risk_level: int, score: float) -> int:
        if risk_level >= 3:
            return 1
        elif risk_level >= 2:
            return 2
        elif risk_level >= 1:
            return 3
        else:
            return 4
    
    def _generate_intervention_suggestions(self, risk_level: int, score: float,
                                             gpa_score: float, drop_score: float,
                                             chain_score: float) -> List[str]:
        suggestions = []
        
        if risk_level >= 2:
            suggestions.append("【紧急】建议立即启动干预帮扶程序")
        
        if gpa_score > 40:
            suggestions.append("GPA呈持续下降趋势，建议：")
            suggestions.append("  1. 分析各学期成绩下滑原因")
            suggestions.append("  2. 检查是否存在学习适应性问题")
            suggestions.append("  3. 考虑调整学习策略或课程负荷")
        
        if drop_score > 40:
            suggestions.append("存在单科断崖式下滑，建议：")
            suggestions.append("  1. 针对性分析弱势科目")
            suggestions.append("  2. 安排学科教师进行一对一辅导")
            suggestions.append("  3. 关注是否存在突发个人问题")
        
        if chain_score > 30:
            suggestions.append("存在先修课连锁风险，建议：")
            suggestions.append("  1. 梳理先修课依赖关系图谱")
            suggestions.append("  2. 优先补足先修课知识短板")
            suggestions.append("  3. 考虑课程缓修或补课方案")
        
        if risk_level == 3:
            suggestions.append("【极高风险】综合干预建议：")
            suggestions.append("  1. 成立专项帮扶小组")
            suggestions.append("  2. 制定个性化学习计划")
            suggestions.append("  3. 定期跟踪评估（每周1次）")
            suggestions.append("  4. 考虑心理干预支持")
        elif risk_level == 2:
            suggestions.append("【高风险】综合干预建议：")
            suggestions.append("  1. 安排学习导师对接")
            suggestions.append("  2. 制定中期改进目标")
            suggestions.append("  3. 每两周跟踪评估一次")
        
        if not suggestions:
            suggestions.append("当前风险较低，建议：")
            suggestions.append("  1. 持续关注学习动态")
            suggestions.append("  2. 鼓励保持良好学习状态")
            suggestions.append("  3. 定期回顾学业进展")
        
        return suggestions


class AdvancedEarlyWarningSystem:
    """
    高级学业预警系统整合类
    整合所有分析功能，提供统一接口
    """
    
    def __init__(self):
        self.gpa_analyzer = GPATrendAnalyzer()
        self.drop_analyzer = ScoreDropAnalyzer()
        self.prereq_analyzer = PrerequisiteDependencyAnalyzer()
        self.risk_calculator = ComprehensiveRiskCalculator()
    
    def analyze_student(self, student_data: Dict, gpa_records: List[Dict] = None,
                        score_records: List[Dict] = None, class_stats: Dict = None,
                        prerequisites: List[Dict] = None, courses: List[Dict] = None,
                        decision_tree_result: Dict = None) -> Dict:
        
        gpa_result = self.gpa_analyzer.analyze_student_trend(gpa_records or [])
        
        drop_result = self.drop_analyzer.analyze_student_scores(
            score_records or [], class_stats
        )
        
        if prerequisites:
            self.prereq_analyzer.build_graph(prerequisites, courses)
        
        chain_result = self.prereq_analyzer.analyze_student_prerequisites(
            student_data.get('student_id', ''),
            score_records or []
        )
        
        dt_risk = decision_tree_result.get('risk_level') if decision_tree_result else None
        dt_prob = decision_tree_result.get('risk_probability') if decision_tree_result else None
        
        comprehensive_result = self.risk_calculator.calculate(
            gpa_trend_score=gpa_result.get('gpa_trend_score', 0),
            score_drop_score=drop_result.get('drop_score', 0),
            chain_risk_score=chain_result.get('chain_risk_score', 0),
            decision_tree_risk=dt_risk,
            decision_tree_prob=dt_prob
        )
        
        all_warnings = []
        all_warnings.extend(gpa_result.get('warnings', []))
        all_warnings.extend(drop_result.get('alerts', []))
        all_warnings.extend(chain_result.get('chain_alerts', []))
        
        return {
            'student_id': student_data.get('student_id'),
            'student_name': student_data.get('name'),
            'comprehensive_risk': comprehensive_result,
            'gpa_analysis': gpa_result,
            'score_drop_analysis': drop_result,
            'chain_risk_analysis': chain_result,
            'all_warnings': all_warnings,
            'analysis_timestamp': datetime.now().isoformat()
        }
