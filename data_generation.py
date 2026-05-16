"""
生成测试数据 - 物流网络集包优化

该脚本生成问题所需的四个附件表数据
"""

import pandas as pd
import numpy as np
import os
from datetime import datetime, timedelta

# 设置随机种子以确保可重复性
np.random.seed(42)

def generate_table1_routing():
    """
    附件表1：首-末分拣流向的走货路由
    包含92个分拣中心的路由信息
    """
    # 生成92个分拣中心
    n_centers = 92
    center_ids = [f"C{i:03d}" for i in range(1, n_centers + 1)]
    
    # 生成OD流向和路由（使用更少的流向以加快处理）
    routes = []
    flow_id = 1
    
    # 为每个OD对生成路由（减少流向数量以提高速度）
    for origin in center_ids[:15]:  # 起点
        for destination in center_ids[-15:]:  # 终点
            if origin != destination:
                # 随机生成中间分拣点
                intermediate_count = np.random.randint(1, 4)
                intermediate = np.random.choice(center_ids[30:62], size=intermediate_count, replace=False)
                
                # 构建路由: 起点 -> 中间节点 -> 终点
                routing_path = [origin] + list(intermediate) + [destination]
                
                routes.append({
                    '流向ID': flow_id,
                    '首分拣': origin,
                    '末分拣': destination,
                    '走货路由': '->'.join(routing_path),
                    '路由长度': len(routing_path)
                })
                flow_id += 1
    
    df_routing = pd.DataFrame(routes)
    return df_routing

def generate_table2_volume():
    """
    附件表2：历史6个月首-末分拣中心流向的货量
    """
    # 从表1获取流向
    df_routing = generate_table1_routing()
    
    volumes = []
    # 6个月的每日数据（约180天，使用更短的数据进行快速测试）
    start_date = datetime(2025, 11, 1)
    
    for _, row in df_routing.iterrows():
        flow_id = row['流向ID']
        
        # 每个流向的基础流量（不同OD对不同）
        base_volume = np.random.randint(100, 5000)
        
        # 生成180天的日均数据
        for day in range(180):
            current_date = start_date + timedelta(days=day)
            
            # 添加趋势和季节变化
            trend = 1.0 + (day / 180) * 0.1  # 轻微上升趋势
            seasonality = 1.0 + 0.2 * np.sin(2 * np.pi * day / 30)  # 月周期
            noise = np.random.normal(1.0, 0.1)  # 随机波动
            
            daily_volume = int(base_volume * trend * seasonality * noise)
            daily_volume = max(0, daily_volume)
            
            volumes.append({
                '流向ID': flow_id,
                '首分拣': row['首分拣'],
                '末分拣': row['末分拣'],
                '日期': current_date.strftime('%Y-%m-%d'),
                '货量': daily_volume
            })
    
    df_volume = pd.DataFrame(volumes)
    return df_volume

def generate_table3_facility():
    """
    附件表3：分拣中心的机器和人工集包成本及产能
    """
    n_centers = 92
    center_ids = [f"C{i:03d}" for i in range(1, n_centers + 1)]
    
    facilities = []
    for center_id in center_ids:
        facilities.append({
            '分拣中心': center_id,
            '机器集包单价（元/件）': np.random.uniform(0.5, 2.0),
            '人工集包单价（元/件）': np.random.uniform(1.0, 3.0),
            '人工集包流向数上限': np.random.randint(5, 20),
            '日处理能力上限（件）': np.random.randint(10000, 100000),
            '机器格口数': np.random.randint(100, 500)
        })
    
    df_facility = pd.DataFrame(facilities)
    return df_facility

def generate_table4_equipment():
    """
    附件表4：可购买的设备选项
    包含格口数量、产能限制、折旧年限、成本
    """
    equipment = [
        {
            '设备类型': '小型集包机',
            '格口数': 50,
            '日处理能力（件）': 5000,
            '折旧年限（年）': 3,
            '购置成本（万元）': 3.0
        },
        {
            '设备类型': '中型集包机',
            '格口数': 100,
            '日处理能力（件）': 15000,
            '折旧年限（年）': 5,
            '购置成本（万元）': 8.0
        },
        {
            '设备类型': '大型集包机',
            '格口数': 200,
            '日处理能力（件）': 40000,
            '折旧年限（年）': 7,
            '购置成本（万元）': 20.0
        },
        {
            '设备类型': '自动分拣系统',
            '格口数': 300,
            '日处理能力（件）': 80000,
            '折旧年限（年）': 10,
            '购置成本（万元）': 50.0
        }
    ]
    
    df_equipment = pd.DataFrame(equipment)
    return df_equipment

def save_all_data():
    """保存所有数据到Excel文件"""
    output_dir = '/home/runner/work/uuz/uuz/data'
    os.makedirs(output_dir, exist_ok=True)
    
    print("生成附件表1：走货路由...")
    df_routing = generate_table1_routing()
    df_routing.to_excel(f'{output_dir}/table1_routing.xlsx', index=False)
    print(f"  完成：{len(df_routing)}条路由")
    
    print("生成附件表2：货量历史数据...")
    df_volume = generate_table2_volume()
    df_volume.to_excel(f'{output_dir}/table2_volume.xlsx', index=False)
    print(f"  完成：{len(df_volume)}条记录")
    
    print("生成附件表3：分拣中心规格...")
    df_facility = generate_table3_facility()
    df_facility.to_excel(f'{output_dir}/table3_facility.xlsx', index=False)
    print(f"  完成：{len(df_facility)}个分拣中心")
    
    print("生成附件表4：设备选项...")
    df_equipment = generate_table4_equipment()
    df_equipment.to_excel(f'{output_dir}/table4_equipment.xlsx', index=False)
    print(f"  完成：{len(df_equipment)}种设备")
    
    return df_routing, df_volume, df_facility, df_equipment

if __name__ == '__main__':
    save_all_data()
    print("\n✓ 所有数据文件已生成！")
