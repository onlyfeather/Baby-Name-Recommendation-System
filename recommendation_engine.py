import sqlite3
import os
from typing import List, Dict, Optional
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re

class NameRecommendationEngine:
    """智能姓名推荐引擎"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn = None
        self.name_features = {}
        self.vectorizer = None
        self.name_vectors = None
        self.all_names = []
        
    def connect_db(self):
        """连接数据库"""
        if self.conn is None:
            self.conn = sqlite3.connect(self.db_path)
            self.conn.row_factory = sqlite3.Row
    
    def close_db(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
            self.conn = None
    
    def get_name_statistics(self, name: str, sex: str) -> Dict:
        """获取名字的统计信息"""
        self.connect_db()
        
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT 
                name, sex,
                AVG(rank) as avg_rank,
                AVG(count) as avg_count,
                AVG(proportion) as avg_proportion,
                AVG(trend_slope) as avg_trend,
                COUNT(*) as years_appeared,
                MAX(year) as latest_year,
                MIN(year) as first_year
            FROM baby_names 
            WHERE name = ? AND sex = ?
            GROUP BY name, sex
        ''', (name, sex))
        
        result = cursor.fetchone()
        if result:
            return dict(result)
        return None
    
    def extract_name_features(self, name: str) -> Dict:
        """提取名字的特征"""
        features = {
            'length': len(name),
            'starts_with_vowel': name[0].lower() in 'aeiou',
            'ends_with_vowel': name[-1].lower() in 'aeiou',
            'has_double_letter': bool(re.search(r'(.)\1', name.lower())),
            'syllable_count': self.estimate_syllables(name),
            'is_classic': self.is_classic_name(name),
            'is_modern': self.is_modern_name(name)
        }
        return features
    
    def estimate_syllables(self, name: str) -> int:
        """估计音节数量（简化版）"""
        name_lower = name.lower()
        # 简单的音节计数规则
        vowels = 'aeiouy'
        count = 0
        prev_char_vowel = False
        
        for char in name_lower:
            if char in vowels:
                if not prev_char_vowel:
                    count += 1
                prev_char_vowel = True
            else:
                prev_char_vowel = False
        
        return max(1, count)
    
    def is_classic_name(self, name: str) -> bool:
        """判断是否为经典名字（出现时间早且持续时间长）"""
        self.connect_db()
        
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT MIN(year) as first_year, COUNT(DISTINCT year) as years_count
            FROM baby_names 
            WHERE name = ?
        ''', (name,))
        
        result = cursor.fetchone()
        if result:
            first_year = result['first_year']
            years_count = result['years_count']
            # 如果首次出现在1950年之前且出现在超过50个年份中，认为是经典名字
            return first_year < 1950 and years_count > 50
        return False
    
    def is_modern_name(self, name: str) -> bool:
        """判断是否为现代名字（近期流行）"""
        self.connect_db()
        
        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT MAX(year) as latest_year, AVG(rank) as avg_rank
            FROM baby_names 
            WHERE name = ? AND year >= 2000
        ''', (name,))
        
        result = cursor.fetchone()
        if result:
            latest_year = result['latest_year']
            avg_rank = result['avg_rank']
            # 如果最近出现在2010年后且平均排名靠前，认为是现代名字
            return latest_year >= 2010 and avg_rank < 1000
        return False
    
    def build_similarity_model(self, sex: str, year: Optional[int] = None):
        """构建名字相似度模型"""
        self.connect_db()
        
        # 获取名字列表
        if year:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT DISTINCT name 
                FROM baby_names 
                WHERE sex = ? AND year = ? AND rank <= 1000
            ''', (sex, year))
        else:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT DISTINCT name 
                FROM baby_names 
                WHERE sex = ? AND rank <= 1000
            ''', (sex,))
        
        self.all_names = [row['name'] for row in cursor.fetchall()]
        
        if not self.all_names:
            return
        
        # 使用TF-IDF向量化名字
        self.vectorizer = TfidfVectorizer(
            analyzer='char', 
            ngram_range=(2, 3),  # 使用2-3个字符的n-gram
            min_df=1
        )
        
        # 将名字转换为小写进行向量化
        name_strings = [name.lower() for name in self.all_names]
        self.name_vectors = self.vectorizer.fit_transform(name_strings)
    
    def find_similar_names(self, target_name: str, sex: str, top_n: int = 10, 
                          year: Optional[int] = None) -> List[Dict]:
        """查找相似的名字"""
        if not self.all_names or self.vectorizer is None:
            self.build_similarity_model(sex, year)
        
        if target_name.lower() not in [name.lower() for name in self.all_names]:
            # 如果目标名字不在数据库中，使用基于特征的方法
            return self.find_names_by_features(target_name, sex, top_n, year)
        
        # 计算相似度
        target_vector = self.vectorizer.transform([target_name.lower()])
        similarities = cosine_similarity(target_vector, self.name_vectors).flatten()
        
        # 获取最相似的名字
        similar_indices = similarities.argsort()[::-1][1:top_n+1]  # 排除自身
        
        results = []
        for idx in similar_indices:
            similar_name = self.all_names[idx]
            similarity_score = similarities[idx]
            
            # 获取名字的统计信息
            stats = self.get_name_statistics(similar_name, sex)
            if stats:
                results.append({
                    'name': similar_name,
                    'similarity_score': float(similarity_score),
                    **stats
                })
        
        return results
    
    def find_names_by_features(self, target_name: str, sex: str, top_n: int = 10,
                              year: Optional[int] = None) -> List[Dict]:
        """基于特征查找相似名字"""
        target_features = self.extract_name_features(target_name)
        
        self.connect_db()
        
        # 获取候选名字
        if year:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT DISTINCT name 
                FROM baby_names 
                WHERE sex = ? AND year = ? AND rank <= 1000
            ''', (sex, year))
        else:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT DISTINCT name 
                FROM baby_names 
                WHERE sex = ? AND rank <= 1000
            ''', (sex,))
        
        candidate_names = [row['name'] for row in cursor.fetchall()]
        
        # 计算特征相似度
        name_scores = []
        for name in candidate_names:
            if name.lower() == target_name.lower():
                continue
                
            features = self.extract_name_features(name)
            similarity = self.calculate_feature_similarity(target_features, features)
            
            stats = self.get_name_statistics(name, sex)
            if stats:
                name_scores.append({
                    'name': name,
                    'similarity_score': similarity,
                    **stats
                })
        
        # 按相似度排序并返回前N个
        name_scores.sort(key=lambda x: x['similarity_score'], reverse=True)
        return name_scores[:top_n]
    
    def calculate_feature_similarity(self, features1: Dict, features2: Dict) -> float:
        """计算特征相似度"""
        score = 0
        total_weight = 0
        
        # 长度相似度
        length_diff = abs(features1['length'] - features2['length'])
        length_sim = max(0, 1 - length_diff / 10)  # 假设最大长度差为10
        score += length_sim * 0.3
        total_weight += 0.3
        
        # 音节数量相似度
        syllable_diff = abs(features1['syllable_count'] - features2['syllable_count'])
        syllable_sim = max(0, 1 - syllable_diff / 3)  # 假设最大音节差为3
        score += syllable_sim * 0.2
        total_weight += 0.2
        
        # 其他布尔特征相似度
        bool_features = ['starts_with_vowel', 'ends_with_vowel', 'has_double_letter', 
                        'is_classic', 'is_modern']
        for feature in bool_features:
            if features1[feature] == features2[feature]:
                score += 0.1
            total_weight += 0.1
        
        # 归一化分数
        if total_weight > 0:
            return score / total_weight
        return 0
    
    def recommend_names(self, preferences: Dict) -> List[Dict]:
        """基于偏好推荐名字"""
        sex = preferences.get('sex', 'F')
        year = preferences.get('year', 2024)
        style = preferences.get('style', 'balanced')  # balanced, classic, modern, trendy
        popularity = preferences.get('popularity', 'medium')  # high, medium, low
        starting_letter = preferences.get('starting_letter', '')
        max_length = preferences.get('max_length', 12)
        
        self.connect_db()
        
        # 构建基础查询
        query = '''
            SELECT name, sex, year, rank, count, proportion, trend_slope
            FROM baby_names 
            WHERE sex = ? AND year = ?
        '''
        params = [sex, year]
        
        # 添加风格过滤
        if style == 'classic':
            query += ' AND year <= 1950 AND rank <= 500'
        elif style == 'modern':
            query += ' AND year >= 2000 AND rank <= 300'
        elif style == 'trendy':
            query += ' AND trend_slope < -0.5 AND rank <= 200'
        else:  # balanced
            query += ' AND rank <= 1000'
        
        # 添加流行度过滤
        if popularity == 'high':
            query += ' AND rank <= 100'
        elif popularity == 'low':
            query += ' AND rank BETWEEN 500 AND 1000'
        else:  # medium
            query += ' AND rank BETWEEN 100 AND 500'
        
        # 添加首字母过滤
        if starting_letter:
            query += ' AND name LIKE ?'
            params.append(f'{starting_letter}%')
        
        # 添加长度过滤
        query += ' AND LENGTH(name) <= ?'
        params.append(max_length)
        
        # 按排名排序
        query += ' ORDER BY rank ASC LIMIT 50'
        
        cursor = self.conn.cursor()
        cursor.execute(query, params)
        
        results = []
        for row in cursor.fetchall():
            name_data = dict(row)
            
            # 计算综合评分
            score = self.calculate_recommendation_score(name_data, preferences)
            name_data['recommendation_score'] = score
            results.append(name_data)
        
        # 按推荐分数排序
        results.sort(key=lambda x: x['recommendation_score'], reverse=True)
        return results[:20]  # 返回前20个推荐
    
    def calculate_recommendation_score(self, name_data: Dict, preferences: Dict) -> float:
        """计算推荐分数"""
        score = 0
        
        # 排名分数（排名越靠前分数越高）
        rank = name_data.get('rank') or name_data.get('Rank')
        if rank is not None:
            rank_score = max(0, 1 - (rank / 1000))
            score += rank_score * 0.4
        
        # 趋势分数（趋势越好分数越高）
        trend_slope = name_data.get('trend_slope') or name_data.get('Trend_Slope')
        if trend_slope is not None:
            trend_score = max(0, min(1, -trend_slope / 2))  # 趋势斜率为负表示上升
            score += trend_score * 0.3
        
        # 流行度分数（数量越多分数越高，但避免过于流行）
        count = name_data.get('count') or name_data.get('Count')
        if count is not None:
            count_score = min(1, count / 50000)  # 假设最大数量为50000
            score += count_score * 0.2
        
        # 风格匹配分数
        style = preferences.get('style', 'balanced')
        year = name_data.get('year') or name_data.get('Year')
        if year is not None:
            if style == 'classic' and year <= 1950:
                score += 0.1
            elif style == 'modern' and year >= 2000:
                score += 0.1
            elif style == 'trendy' and trend_slope is not None and trend_slope < -0.5:
                score += 0.1
            else:
                score += 0.05  # balanced风格的基础分
        
        return score
