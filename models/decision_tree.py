import os
import joblib
import numpy as np
import pandas as pd
from datetime import datetime
from sklearn.tree import DecisionTreeClassifier, plot_tree, export_text
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, classification_report
from sklearn.preprocessing import LabelEncoder, StandardScaler
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from config import Config

class AcademicWarningModel:
    def __init__(self, model_path=None):
        self.model_path = model_path or os.path.join('models', 'trained', 'decision_tree_model.pkl')
        self.scaler_path = os.path.join('models', 'trained', 'scaler.pkl')
        self.label_encoder_path = os.path.join('models', 'trained', 'label_encoder.pkl')
        self.model = None
        self.scaler = StandardScaler()
        self.label_encoder = LabelEncoder()
        self.feature_names = Config.FEATURE_COLUMNS
        self.is_trained = False
        self.metrics = {}
        
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
    
    def preprocess_data(self, df, is_training=True):
        required_columns = self.feature_names + ['risk_level'] if is_training else self.feature_names
        
        for col in required_columns:
            if col not in df.columns and col != 'risk_level':
                raise ValueError(f"缺少必要的特征列: {col}")
        
        X = df[self.feature_names].copy()
        
        X = X.fillna(X.mean())
        
        if is_training and 'risk_level' in df.columns:
            y = df['risk_level']
            y = self.label_encoder.fit_transform(y)
        else:
            y = None
        
        if is_training:
            X_scaled = self.scaler.fit_transform(X)
            joblib.dump(self.scaler, self.scaler_path)
            joblib.dump(self.label_encoder, self.label_encoder_path)
        else:
            if os.path.exists(self.scaler_path):
                self.scaler = joblib.load(self.scaler_path)
            X_scaled = self.scaler.transform(X)
        
        return X_scaled, y
    
    def train(self, df, test_size=0.2, random_state=42, **kwargs):
        X, y = self.preprocess_data(df, is_training=True)
        
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=random_state, stratify=y
        )
        
        default_params = {
            'criterion': 'gini',
            'max_depth': 5,
            'min_samples_split': 5,
            'min_samples_leaf': 2,
            'random_state': random_state
        }
        default_params.update(kwargs)
        
        self.model = DecisionTreeClassifier(**default_params)
        self.model.fit(X_train, y_train)
        
        y_pred = self.model.predict(X_test)
        y_prob = self.model.predict_proba(X_test)
        
        self.metrics = {
            'accuracy': accuracy_score(y_test, y_pred),
            'precision_macro': precision_score(y_test, y_pred, average='macro', zero_division=0),
            'recall_macro': recall_score(y_test, y_pred, average='macro', zero_division=0),
            'f1_macro': f1_score(y_test, y_pred, average='macro', zero_division=0),
            'classification_report': classification_report(y_test, y_pred, target_names=[str(i) for i in np.unique(y)], output_dict=True)
        }
        
        cv_scores = cross_val_score(self.model, X, y, cv=5)
        self.metrics['cv_accuracy_mean'] = cv_scores.mean()
        self.metrics['cv_accuracy_std'] = cv_scores.std()
        
        self.is_trained = True
        self.save()
        
        return self.metrics
    
    def predict(self, features):
        if not self.is_trained:
            if os.path.exists(self.model_path):
                self.load()
            else:
                raise ValueError("模型未训练且未找到已保存的模型文件")
        
        if isinstance(features, dict):
            features = pd.DataFrame([features])
        elif isinstance(features, (list, np.ndarray)):
            if len(features) == len(self.feature_names):
                features = pd.DataFrame([features], columns=self.feature_names)
            else:
                features = pd.DataFrame(features, columns=self.feature_names)
        
        X, _ = self.preprocess_data(features, is_training=False)
        
        predictions = self.model.predict(X)
        probabilities = self.model.predict_proba(X)
        
        if os.path.exists(self.label_encoder_path):
            self.label_encoder = joblib.load(self.label_encoder_path)
            predictions = self.label_encoder.inverse_transform(predictions)
        
        results = []
        for i, (pred, prob) in enumerate(zip(predictions, probabilities)):
            risk_prob = max(prob)
            results.append({
                'risk_level': int(pred),
                'risk_probability': float(risk_prob),
                'probabilities': {str(j): float(p) for j, p in enumerate(prob)}
            })
        
        return results[0] if len(results) == 1 else results
    
    def get_feature_importance(self):
        if not self.model:
            raise ValueError("模型未训练")
        
        importance = self.model.feature_importances_
        return {
            name: float(imp) 
            for name, imp in zip(self.feature_names, importance)
        }
    
    def get_tree_structure(self, as_text=False):
        if not self.model:
            raise ValueError("模型未训练")
        
        if as_text:
            return export_text(self.model, feature_names=self.feature_names)
        
        return {
            'n_features': self.model.n_features_in_,
            'n_classes': len(self.model.classes_),
            'max_depth': self.model.get_depth(),
            'n_leaves': self.model.get_n_leaves(),
            'feature_importance': self.get_feature_importance()
        }
    
    def visualize_tree(self, output_path=None, figsize=(16, 10)):
        if not self.model:
            raise ValueError("模型未训练")
        
        output_path = output_path or os.path.join('static', 'images', 'decision_tree.png')
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        fig, ax = plt.subplots(figsize=figsize)
        plot_tree(
            self.model,
            feature_names=self.feature_names,
            class_names=[str(c) for c in self.model.classes_],
            filled=True,
            rounded=True,
            proportion=True,
            ax=ax
        )
        plt.tight_layout()
        plt.savefig(output_path, dpi=150, bbox_inches='tight')
        plt.close()
        
        return output_path
    
    def save(self):
        if not self.model:
            raise ValueError("没有可保存的模型")
        
        joblib.dump(self.model, self.model_path)
        joblib.dump(self.scaler, self.scaler_path)
        joblib.dump(self.label_encoder, self.label_encoder_path)
        
        return self.model_path
    
    def load(self):
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"模型文件不存在: {self.model_path}")
        
        self.model = joblib.load(self.model_path)
        
        if os.path.exists(self.scaler_path):
            self.scaler = joblib.load(self.scaler_path)
        if os.path.exists(self.label_encoder_path):
            self.label_encoder = joblib.load(self.label_encoder_path)
        
        self.is_trained = True
        return self

def generate_sample_data(n_samples=1000, random_state=42):
    np.random.seed(random_state)
    
    data = []
    for _ in range(n_samples):
        avg_score = np.random.normal(75, 15)
        avg_score = max(0, min(100, avg_score))
        
        fail_count = np.random.poisson(1) if avg_score < 60 else np.random.poisson(0.3)
        
        attendance_rate = np.random.normal(0.85, 0.15)
        attendance_rate = max(0, min(1, attendance_rate))
        
        homework_submit_rate = np.random.normal(0.8, 0.2)
        homework_submit_rate = max(0, min(1, homework_submit_rate))
        
        exam_score_trend = np.random.normal(0, 10)
        
        risk_score = (
            (100 - avg_score) * 0.3 +
            fail_count * 20 +
            (1 - attendance_rate) * 50 +
            (1 - homework_submit_rate) * 30 +
            (-exam_score_trend if exam_score_trend < 0 else 0) * 0.5
        )
        
        if risk_score < 25:
            risk_level = 0
        elif risk_score < 50:
            risk_level = 1
        else:
            risk_level = 2
        
        data.append({
            'avg_score': avg_score,
            'fail_count': fail_count,
            'attendance_rate': attendance_rate,
            'homework_submit_rate': homework_submit_rate,
            'exam_score_trend': exam_score_trend,
            'risk_level': risk_level
        })
    
    return pd.DataFrame(data)
