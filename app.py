from flask import Flask, jsonify, request, render_template
import sqlite3
import os
from datetime import datetime
from recommendation_engine import NameRecommendationEngine
import humanize

app = Flask(__name__)

# 注册 humanize 的过滤器
@app.template_filter('intcomma')
def intcomma_filter(value):
    return humanize.intcomma(value)


# 数据库文件路径
DATABASE = os.path.join(app.instance_path, 'baby_names.db')


def get_db_connection():
    """辅助函数：获取数据库连接"""
    conn = sqlite3.connect(DATABASE)
    # 设置返回字典形式的行，这样可以通过列名访问数据
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    """主页 - 渲染一个包含动态数据的欢迎和文档页面"""
    conn = get_db_connection()
    try:
        # 查询数据库统计信息，用于动态展示
        stats_data = conn.execute('''
            SELECT 
                MIN(year) as min_year,
                MAX(year) as max_year,
                COUNT(DISTINCT name) as unique_names
            FROM baby_names
        ''').fetchone()

        # 将查询结果转换为字典，以便模板访问
        stats = dict(stats_data) if stats_data else {}

        # 获取最新的年份用于生成示例链接，如果数据库为空则提供一个默认值
        latest_year = stats.get('max_year', 2023)

    except Exception:
        # 如果查询失败，提供空数据，防止页面崩溃
        stats = {}
        latest_year = 2023
    finally:
        conn.close()

    # 使用 render_template 渲染 HTML 文件，并传入动态数据
    return render_template('index.html', stats=stats, latest_year=latest_year)


@app.route('/api/popular/<int:year>/<string:sex>')
def get_popular_names(year, sex):
    """API端点1：获取指定年份和性别下最流行的N个名字"""
    # 从查询参数中获取限制数量，默认10个
    limit = request.args.get('limit', default=10, type=int)

    # 验证性别参数
    if sex.upper() not in ['M', 'F']:
        return jsonify({'error': 'Sex must be "M" or "F"'}), 400

    conn = get_db_connection()
    try:
        # 查询：按排名升序排列，取前limit个
        names = conn.execute(
            'SELECT name, count, proportion, rank, year FROM baby_names WHERE year = ? AND sex = ? ORDER BY rank ASC LIMIT ?',
            (year, sex.upper(), limit)
        ).fetchall()

        # 将结果转换为字典列表
        names_list = [dict(name) for name in names]
        return jsonify({
            'year': year,
            'sex': sex.upper(),
            'count': len(names_list),
            'names': names_list
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()


@app.route('/api/trending/<int:year>/<string:sex>')
def get_trending_names(year, sex):
    """API端点2：获取趋势上升最快的名字（负斜率最大的名字）"""
    limit = request.args.get('limit', default=10, type=int)

    # 验证性别参数
    if sex.upper() not in ['M', 'F']:
        return jsonify({'error': 'Sex must be "M" or "F"'}), 400

    conn = get_db_connection()
    try:
        # 查询：趋势斜率为负（排名上升），按斜率升序（负得越多，上升越快）
        names = conn.execute(
            'SELECT name, count, rank, trend_slope, year FROM baby_names WHERE year = ? AND sex = ? AND trend_slope < 0 ORDER BY trend_slope ASC LIMIT ?',
            (year, sex.upper(), limit)
        ).fetchall()

        names_list = [dict(name) for name in names]
        return jsonify({
            'year': year,
            'sex': sex.upper(),
            'count': len(names_list),
            'names': names_list
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()


@app.route('/api/search')
def search_names():
    """API端点3：根据用户输入的名字进行模糊搜索"""
    query = request.args.get('q', '')  # 获取查询参数 'q'
    if not query:
        return jsonify({'error': 'Query parameter "q" is required'}), 400

    sex = request.args.get('sex', '')  # 可选性别过滤
    year = request.args.get('year', type=int)  # 可选年份过滤
    limit = request.args.get('limit', default=15, type=int)

    conn = get_db_connection()
    try:
        # 修改SQL查询，添加count字段
        sql = '''
        SELECT DISTINCT name, sex, MAX(year) as latest_year, 
               MAX(rank) as latest_rank, MAX(trend_slope) as trend_slope,
               MAX(count) as latest_count  -- 添加数量字段
        FROM baby_names 
        WHERE name LIKE ?
        '''
        params = [f'%{query}%']

        # 动态添加过滤条件
        if sex:
            sql += ' AND sex = ?'
            params.append(sex.upper())
        if year:
            sql += ' AND year = ?'
            params.append(year)

        sql += ' GROUP BY name, sex ORDER BY latest_rank ASC LIMIT ?'
        params.append(limit)

        names = conn.execute(sql, params).fetchall()
        names_list = [dict(name) for name in names]

        return jsonify({
            'query': query,
            'count': len(names_list),
            'names': names_list
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()


@app.route('/api/stats')
def get_stats():
    """API端点4：获取数据库统计信息"""
    conn = get_db_connection()
    try:
        stats = conn.execute('''
            SELECT 
                MIN(year) as min_year,
                MAX(year) as max_year,
                COUNT(DISTINCT name) as unique_names,
                COUNT(*) as total_records
            FROM baby_names
        ''').fetchone()

        return jsonify(dict(stats))
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        conn.close()


@app.route('/api/recommend/similar')
def recommend_similar_names():
    """API端点5：推荐相似的名字"""
    target_name = request.args.get('name', '')
    sex = request.args.get('sex', 'F')
    year = request.args.get('year', type=int)
    limit = request.args.get('limit', default=10, type=int)
    
    if not target_name:
        return jsonify({'error': 'Name parameter is required'}), 400
    
    if sex.upper() not in ['M', 'F']:
        return jsonify({'error': 'Sex must be "M" or "F"'}), 400
    
    try:
        engine = NameRecommendationEngine(DATABASE)
        similar_names = engine.find_similar_names(target_name, sex.upper(), limit, year)
        engine.close_db()
        
        return jsonify({
            'target_name': target_name,
            'sex': sex.upper(),
            'year': year,
            'count': len(similar_names),
            'names': similar_names
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/recommend/preferences')
def recommend_names_by_preferences():
    """API端点6：基于偏好推荐名字"""
    sex = request.args.get('sex', 'F')
    year = request.args.get('year', default=2024, type=int)
    style = request.args.get('style', 'balanced')  # balanced, classic, modern, trendy
    popularity = request.args.get('popularity', 'medium')  # high, medium, low
    starting_letter = request.args.get('starting_letter', '')
    max_length = request.args.get('max_length', default=12, type=int)
    
    if sex.upper() not in ['M', 'F']:
        return jsonify({'error': 'Sex must be "M" or "F"'}), 400
    
    if style not in ['balanced', 'classic', 'modern', 'trendy']:
        return jsonify({'error': 'Style must be one of: balanced, classic, modern, trendy'}), 400
    
    if popularity not in ['high', 'medium', 'low']:
        return jsonify({'error': 'Popularity must be one of: high, medium, low'}), 400
    
    try:
        preferences = {
            'sex': sex.upper(),
            'year': year,
            'style': style,
            'popularity': popularity,
            'starting_letter': starting_letter,
            'max_length': max_length
        }
        
        engine = NameRecommendationEngine(DATABASE)
        recommendations = engine.recommend_names(preferences)
        engine.close_db()
        
        return jsonify({
            'preferences': preferences,
            'count': len(recommendations),
            'names': recommendations
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/web')
def web_interface():
    """渲染交互式的网页界面，并动态传入可用年份"""
    conn = get_db_connection()
    try:
        # 查询数据库中所有不重复的年份，并按降序排列
        year_rows = conn.execute(
            'SELECT DISTINCT year FROM baby_names ORDER BY year DESC'
        ).fetchall()

        # 将查询结果 (Row对象列表) 转换为简单的年份列表 (数字列表)
        available_years = [row['year'] for row in year_rows]

    except Exception:
        # 如果查询失败，提供一个空列表，避免页面崩溃
        available_years = []
    finally:
        conn.close()

    # 渲染 web_interface.html 模板，并将年份列表传递给它
    return render_template('web_interface.html', years=available_years)


@app.route('/recommend')
def recommendation_interface():
    """渲染智能推荐界面，并动态传入可用年份"""
    conn = get_db_connection()
    try:
        # 查询数据库中所有不重复的年份，并按降序排列
        year_rows = conn.execute(
            'SELECT DISTINCT year FROM baby_names ORDER BY year DESC'
        ).fetchall()

        # 将查询结果 (Row对象列表) 转换为简单的年份列表 (数字列表)
        available_years = [row['year'] for row in year_rows]

    except Exception:
        # 如果查询失败，提供一个空列表，避免页面崩溃
        available_years = []
    finally:
        conn.close()

    # 渲染 recommendation.html 模板，并将年份列表传递给它
    return render_template('recommendation.html', years=available_years)


if __name__ == '__main__':
    # 确保instance文件夹存在
    os.makedirs(app.instance_path, exist_ok=True)

    print("=" * 50)
    print("👶 新生儿名字推荐系统启动中...")
    print("访问地址: http://127.0.0.1:5000")
    print("网页界面: http://127.0.0.1:5000/web")
    print("API文档: http://127.0.0.1:5000/")
    print("=" * 50)

    # 运行应用，debug=True仅用于开发
    app.run(debug=True, host='0.0.0.0', port=5000)
