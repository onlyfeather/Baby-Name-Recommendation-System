import os
import warnings

import numpy as np
import pandas as pd
from scipy.stats import linregress

# 忽略警告
warnings.filterwarnings('ignore')

# 1. 设置参数
start_year = 1880
end_year = 2024
years = list(range(start_year, end_year + 1))
trend_window = 5  # 计算趋势的窗口年数

# 2. 数据加载与合并
all_data_frames = []

for year in years:
    file_path = f"data/raw/yob{year}.txt"
    try:
        df = pd.read_csv(file_path, names=['Name', 'Sex', 'Count'])
        df['Year'] = year
        all_data_frames.append(df)
        print(f"Loaded data for {year}")
    except FileNotFoundError:
        print(f"File for {year} not found. Skipping.")

if not all_data_frames:
    print("Error: No data files were loaded. Please check the file paths.")
    exit()

master_df = pd.concat(all_data_frames, ignore_index=True)
print("Master DataFrame created.")
print(f"Total records: {len(master_df)}")

# 3. 数据清洗与标准化
master_df['Name'] = master_df['Name'].str.title()
master_df['Sex'] = master_df['Sex'].astype('category')
master_df['Year'] = master_df['Year'].astype('int16')
master_df['Count'] = master_df['Count'].astype('int32')
print("Data cleaning and standardization complete.")

# 4. 特征工程
yearly_totals = master_df.groupby(['Year', 'Sex'], observed=True)['Count'].transform('sum')
master_df['Proportion'] = master_df['Count'] / yearly_totals

master_df['Rank'] = master_df.groupby(['Year', 'Sex'], observed=True)['Count'].rank(ascending=False,
                                                                                    method='min').astype(int)
print("Basic features (Proportion and Rank) calculated.")


# 改进的趋势计算函数 - 增加错误处理
def calculate_trend(group):
    try:
        # 获取最近 trend_window 年的数据，按年份排序
        recent_years = group.sort_values('Year').tail(trend_window)

        # 检查数据是否足够
        if len(recent_years) < 2:  # 至少需要2个点才能计算趋势
            return np.nan

        # 检查排名数据是否有效
        if recent_years['Rank'].isna().any() or recent_years['Year'].isna().any():
            return np.nan

        # 检查是否所有排名都相同（会导致除零错误）
        if recent_years['Rank'].std() == 0:
            return 0.0  # 趋势为0，表示稳定

        # 使用线性回归计算趋势
        slope, _, r_value, _, _ = linregress(recent_years['Year'], recent_years['Rank'])

        # 可选：可以基于r_value（决定系数）来过滤掉不显著的趋势
        # if abs(r_value) < 0.5:  # 如果相关性太弱
        #     return 0.0

        return slope

    except Exception as e:
        # 打印错误信息以便调试
        group_name = f"{group['Name'].iloc[0]}-{group['Sex'].iloc[0]}" if len(group) > 0 else "unknown"
        print(f"Error calculating trend for {group_name}: {str(e)}")
        return np.nan


print("Starting trend calculation... This may take a while.")

# 使用更安全的方法计算趋势
# 先筛选出有足够数据的名字
name_counts = master_df.groupby(['Name', 'Sex']).size().reset_index(name='year_count')
valid_names = name_counts[name_counts['year_count'] >= 2]  # 至少需要2年的数据

print(f"Calculating trends for {len(valid_names)} valid name-sex combinations...")

# 合并有效名字的主数据
valid_master_df = pd.merge(master_df, valid_names[['Name', 'Sex']], on=['Name', 'Sex'])

# 计算趋势 - 只对有效数据计算
name_trends = valid_master_df.groupby(['Name', 'Sex'], observed=True).apply(calculate_trend).reset_index()
name_trends.columns = ['Name', 'Sex', 'Trend_Slope']

# 将趋势合并回主数据集
master_df = pd.merge(master_df, name_trends, on=['Name', 'Sex'], how='left')

# 对于没有趋势数据的记录，填充为0（中性趋势）
master_df['Trend_Slope'] = master_df['Trend_Slope'].fillna(0)

print("Trend calculation complete.")

# 5. 保存最终数据集
output_file = f"data/processed/baby_names_{start_year}_{end_year}.parquet"
os.makedirs(os.path.dirname(output_file), exist_ok=True)
master_df.to_parquet(output_file, index=False)
print(f"Final dataset saved to {output_file}")