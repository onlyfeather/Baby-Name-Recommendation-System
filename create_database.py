import pandas as pd
import sqlite3

# 1. 读取处理好的Parquet文件
input_file = "data/processed/baby_names_1880_2024.parquet"
df = pd.read_parquet(input_file)
print("Parquet file loaded successfully.")

# 2. 连接到SQLite数据库（如果不存在则会自动创建）
db_path = "instance/baby_names.db"

import os
os.makedirs("instance", exist_ok=True)

conn = sqlite3.connect(db_path)
print(f"Connected to database at {db_path}")

# 3. 将Pandas DataFrame写入SQLite表
# if_exists='replace' 意味着如果表已存在，则先删除再创建
df.to_sql('baby_names', conn, if_exists='replace', index=False)
print("Table 'baby_names' created and data imported.")

# 4. 为常用查询字段创建索引以大幅提升查询速度
cursor = conn.cursor()
cursor.execute("CREATE INDEX IF NOT EXISTS idx_year_sex ON baby_names (year, sex);")
cursor.execute("CREATE INDEX IF NOT EXISTS idx_name_sex ON baby_names (name, sex);")
cursor.execute("CREATE INDEX IF NOT EXISTS idx_trend ON baby_names (year, sex, trend_slope);")
print("Database indexes created for performance.")

# 5. 验证数据导入
count = pd.read_sql_query("SELECT COUNT(*) AS total_records FROM baby_names;", conn)
print(f"Total records in database: {count.iloc[0]['total_records']}")

# 6. 关闭连接
conn.close()
print("Database setup is complete! Ready for the next step.")