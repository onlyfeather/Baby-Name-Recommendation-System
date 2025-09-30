#!/usr/bin/env python3
"""
前端功能测试脚本
测试姓名推荐系统的所有前端功能
"""

import requests
import json
import time

BASE_URL = "http://127.0.0.1:5000"

def test_api_endpoints():
    """测试所有API端点"""
    print("🧪 开始测试API端点...")
    
    endpoints = [
        ("/api/stats", "GET", "数据库统计信息"),
        ("/api/popular/2023/F", "GET", "2023年女孩流行名字"),
        ("/api/trending/2023/M", "GET", "2023年男孩趋势名字"),
        ("/api/search?q=Oliv", "GET", "搜索包含'Oliv'的名字"),
        ("/api/recommend/similar?name=Olivia&sex=F&year=2023", "GET", "推荐与'Olivia'相似的名字"),
        ("/api/recommend/preferences?sex=F&year=2023&style=modern&popularity=medium", "GET", "基于偏好推荐名字")
    ]
    
    for endpoint, method, description in endpoints:
        try:
            print(f"\n📡 测试: {description}")
            print(f"   URL: {BASE_URL}{endpoint}")
            
            if method == "GET":
                response = requests.get(f"{BASE_URL}{endpoint}")
            
            if response.status_code == 200:
                data = response.json()
                print(f"   ✅ 成功 - 返回 {len(data.get('names', []))} 个结果")
                if 'count' in data:
                    print(f"   结果数量: {data['count']}")
            else:
                print(f"   ❌ 失败 - 状态码: {response.status_code}")
                print(f"   错误信息: {response.text}")
                
        except Exception as e:
            print(f"   ❌ 异常 - {str(e)}")

def test_web_pages():
    """测试网页界面"""
    print("\n\n🌐 开始测试网页界面...")
    
    pages = [
        ("/", "主页"),
        ("/web", "基础查询界面"),
        ("/recommend", "智能推荐界面")
    ]
    
    for page, description in pages:
        try:
            print(f"\n📄 测试: {description}")
            print(f"   URL: {BASE_URL}{page}")
            
            response = requests.get(f"{BASE_URL}{page}")
            
            if response.status_code == 200:
                print(f"   ✅ 成功 - 页面加载正常")
                # 检查页面是否包含关键元素
                if "婴儿名字" in response.text or "新生儿" in response.text:
                    print(f"   ✅ 页面内容正常")
                else:
                    print(f"   ⚠️  警告 - 页面内容可能异常")
            else:
                print(f"   ❌ 失败 - 状态码: {response.status_code}")
                
        except Exception as e:
            print(f"   ❌ 异常 - {str(e)}")

def test_functionality():
    """测试核心功能"""
    print("\n\n🔧 开始测试核心功能...")
    
    # 测试搜索功能
    print("\n🔍 测试搜索功能...")
    try:
        response = requests.get(f"{BASE_URL}/api/search?q=Emma")
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ 搜索成功 - 找到 {data.get('count', 0)} 个结果")
            if data.get('names'):
                print(f"   示例结果: {data['names'][0]['name']}")
        else:
            print(f"   ❌ 搜索失败")
    except Exception as e:
        print(f"   ❌ 搜索异常 - {str(e)}")
    
    # 测试推荐功能
    print("\n🎯 测试推荐功能...")
    try:
        response = requests.get(f"{BASE_URL}/api/recommend/similar?name=Emma&sex=F&year=2023")
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ 推荐成功 - 找到 {data.get('count', 0)} 个相似名字")
            if data.get('names'):
                print(f"   示例推荐: {data['names'][0]['name']}")
        else:
            print(f"   ❌ 推荐失败")
    except Exception as e:
        print(f"   ❌ 推荐异常 - {str(e)}")

def main():
    """主测试函数"""
    print("=" * 60)
    print("👶 新生儿名字推荐系统 - 前端功能测试")
    print("=" * 60)
    
    # 等待服务器启动
    print("⏳ 等待服务器启动...")
    time.sleep(2)
    
    try:
        # 测试API端点
        test_api_endpoints()
        
        # 测试网页界面
        test_web_pages()
        
        # 测试核心功能
        test_functionality()
        
        print("\n" + "=" * 60)
        print("🎉 测试完成！")
        print("=" * 60)
        print("\n📋 系统访问地址:")
        print(f"   主页: {BASE_URL}/")
        print(f"   基础查询: {BASE_URL}/web")
        print(f"   智能推荐: {BASE_URL}/recommend")
        
    except Exception as e:
        print(f"\n❌ 测试过程中出现错误: {str(e)}")
        print("💡 请确保服务器正在运行: python app.py")

if __name__ == "__main__":
    main()
