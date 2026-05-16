"""
问题3：设备投资决策与1年优化
考虑15%年增长率，决策最优设备购置方案和集包规则
"""

import pandas as pd
import numpy as np
from itertools import combinations
import warnings
warnings.filterwarnings('ignore')

class EquipmentInvestmentOptimizer:
    """设备投资优化器"""
    
    def __init__(self, facility_data, equipment_data, consolidation_rules, forecast_data):
        """
        初始化
        :param facility_data: 分拣中心数据
        :param equipment_data: 设备选项数据
        :param consolidation_rules: 集包规则
        :param forecast_data: 预测货量数据
        """
        self.facility_data = facility_data
        self.equipment_data = equipment_data
        self.consolidation_rules = consolidation_rules
        self.forecast_data = forecast_data
        
        # 常数
        self.ANNUAL_GROWTH_RATE = 0.15  # 15%年增长
        self.DAYS_PER_YEAR = 365
        self.MANUAL_COST_PER_PERSON_DAY = 90  # 元
        self.MANUAL_SLOTS_PER_PERSON_DAY = 5  # 格口/人/天
        self.PIECES_PER_SLOT = 100  # 每个格口的包裹数
    
    def calculate_annual_volume(self):
        """
        计算每个中心每年的处理量
        包括现有7天预测和15%增长
        """
        # 获取7天预测的日均量
        daily_volumes = self.forecast_data.groupby('首分拣')['预测货量'].sum().to_dict()
        
        # 年化计算：7天的量 * 52周 / 1周 * 7天 * 1.15增长
        annual_volumes = {}
        for center in self.facility_data['分拣中心']:
            daily_avg = daily_volumes.get(center, 0)
            # 年处理量 = 7天预测平均 * 365/7 * 1.15增长
            annual_volume = daily_avg * (365 / 7) * (1 + self.ANNUAL_GROWTH_RATE)
            annual_volumes[center] = annual_volume
        
        return annual_volumes
    
    def calculate_equipment_cost(self, equipment_row):
        """
        计算单台设备的年成本
        包括折旧
        """
        purchase_cost = equipment_row['购置成本（万元）'] * 10000  # 转换为元
        useful_life = equipment_row['折旧年限（年）']
        annual_depreciation = purchase_cost / useful_life
        
        return annual_depreciation
    
    def find_optimal_equipment_for_center(self, center, annual_volume):
        """
        为单个中心找到最优设备方案
        比较不同的设备组合
        """
        facility_info = self.facility_data[
            self.facility_data['分拣中心'] == center
        ]
        
        if len(facility_info) == 0:
            return None
        
        facility = facility_info.iloc[0]
        daily_volume = annual_volume / 365
        
        # 生成不同的设备方案
        schemes = []
        
        # 方案1：无额外设备，全部人工
        manual_only_cost = self._calculate_manual_cost(daily_volume)
        schemes.append({
            'center': center,
            'scheme': '人工只',
            'equipment': [],
            'equipment_cost': 0,
            'manual_cost': manual_only_cost,
            'total_cost': manual_only_cost,
            'daily_capacity': float('inf')
        })
        
        # 方案2-N：不同的设备组合
        # 尝试单台或多台设备
        for _, eq_row in self.equipment_data.iterrows():
            eq_type = eq_row['设备类型']
            eq_capacity = eq_row['日处理能力（件）']
            eq_cost = self.calculate_equipment_cost(eq_row)
            
            # 单台设备
            if daily_volume <= eq_capacity:
                # 设备足够处理全部
                cost = eq_cost
                capacity = eq_capacity
            else:
                # 需要多台设备
                num_machines = int(np.ceil(daily_volume / eq_capacity))
                cost = eq_cost * num_machines
                capacity = eq_capacity * num_machines
            
            # 考虑还需要的人工
            remaining_volume = max(0, daily_volume - capacity)
            manual_cost = self._calculate_manual_cost(remaining_volume)
            
            schemes.append({
                'center': center,
                'scheme': f'{eq_type}',
                'equipment': eq_type,
                'equipment_count': int(np.ceil(daily_volume / eq_capacity)) if daily_volume > eq_capacity else 1,
                'equipment_cost': cost,
                'manual_cost': manual_cost,
                'total_cost': cost + manual_cost,
                'daily_capacity': capacity
            })
        
        # 多设备组合方案（尝试2-3种设备搭配）
        for r in range(2, min(3, len(self.equipment_data) + 1)):
            for eq_combo in combinations(self.equipment_data.iterrows(), r):
                combo_capacity = 0
                combo_cost = 0
                
                for _, eq_row in eq_combo:
                    eq_capacity = eq_row['日处理能力（件）']
                    eq_cost = self.calculate_equipment_cost(eq_row)
                    combo_capacity += eq_capacity
                    combo_cost += eq_cost
                
                remaining_volume = max(0, daily_volume - combo_capacity)
                manual_cost = self._calculate_manual_cost(remaining_volume)
                
                eq_names = '+'.join([row['设备类型'] for _, row in eq_combo])
                schemes.append({
                    'center': center,
                    'scheme': eq_names,
                    'equipment': eq_names,
                    'equipment_cost': combo_cost,
                    'manual_cost': manual_cost,
                    'total_cost': combo_cost + manual_cost,
                    'daily_capacity': combo_capacity
                })
        
        # 找到成本最低的方案
        best_scheme = min(schemes, key=lambda x: x['total_cost'])
        return best_scheme
    
    def _calculate_manual_cost(self, daily_volume):
        """
        计算人工集包成本
        :param daily_volume: 日处理量
        :return: 年成本
        """
        if daily_volume <= 0:
            return 0
        
        # 每人每天可处理 5 个格口，每个格口约 100 件
        daily_capacity_per_person = self.MANUAL_SLOTS_PER_PERSON_DAY * self.PIECES_PER_SLOT
        
        # 需要的人天数
        people_days_per_day = daily_volume / daily_capacity_per_person
        
        # 年成本 = 人数 * 每日工资 * 工作天数
        annual_cost = people_days_per_day * self.MANUAL_COST_PER_PERSON_DAY * self.DAYS_PER_YEAR
        
        return annual_cost
    
    def optimize_all_centers(self):
        """
        为所有分拣中心优化设备方案
        """
        # 计算年处理量
        annual_volumes = self.calculate_annual_volume()
        
        print("计算每个分拣中心的最优设备方案...")
        optimal_schemes = []
        
        for _, facility_row in self.facility_data.iterrows():
            center = facility_row['分拣中心']
            annual_volume = annual_volumes.get(center, 0)
            
            # 为该中心找最优方案
            best_scheme = self.find_optimal_equipment_for_center(center, annual_volume)
            
            if best_scheme:
                best_scheme['annual_volume'] = annual_volume
                best_scheme['daily_volume'] = annual_volume / 365
                optimal_schemes.append(best_scheme)
        
        df_schemes = pd.DataFrame(optimal_schemes)
        return df_schemes
    
    def generate_optimized_consolidation_rules(self, equipment_schemes):
        """
        根据设备方案生成优化后的集包规则
        如果设备产能不足，可能需要调整集包策略
        """
        optimized_rules = self.consolidation_rules.copy()
        
        # 为每个规则添加对应设备方案的信息
        for idx, rule in optimized_rules.iterrows():
            origin = rule['首分拣']
            
            # 查找对应的设备方案
            eq_scheme = equipment_schemes[equipment_schemes['center'] == origin]
            
            if len(eq_scheme) > 0:
                scheme = eq_scheme.iloc[0]
                optimized_rules.at[idx, '设备配置'] = scheme['equipment']
                optimized_rules.at[idx, '年处理量'] = scheme['annual_volume']
            else:
                optimized_rules.at[idx, '设备配置'] = '人工只'
                optimized_rules.at[idx, '年处理量'] = 0
        
        return optimized_rules


def optimize_equipment_and_consolidation(
    facility_file, equipment_file, consolidation_file, forecast_file
):
    """
    主函数：执行设备投资和集包规则优化
    """
    print("读取输入数据...")
    df_facility = pd.read_excel(facility_file)
    df_equipment = pd.read_excel(equipment_file)
    df_consolidation = pd.read_excel(consolidation_file)
    df_forecast = pd.read_excel(forecast_file)
    
    print(f"分拣中心：{len(df_facility)} 个")
    print(f"设备选项：{len(df_equipment)} 种")
    print(f"集包规则：{len(df_consolidation)} 条")
    
    # 创建优化器
    optimizer = EquipmentInvestmentOptimizer(
        df_facility, df_equipment, df_consolidation, df_forecast
    )
    
    # 执行优化
    print("执行设备投资优化...")
    equipment_schemes = optimizer.optimize_all_centers()
    
    # 生成优化后的集包规则
    print("生成优化后的集包规则...")
    optimized_rules = optimizer.generate_optimized_consolidation_rules(equipment_schemes)
    
    return equipment_schemes, optimized_rules


if __name__ == '__main__':
    facility_file = '/home/runner/work/uuz/uuz/data/table3_facility.xlsx'
    equipment_file = '/home/runner/work/uuz/uuz/data/table4_equipment.xlsx'
    consolidation_file = '/home/runner/work/uuz/uuz/result_table2_consolidation.xlsx'
    forecast_file = '/home/runner/work/uuz/uuz/result_table1_forecast.xlsx'
    
    # 执行优化
    equipment_schemes, optimized_rules = optimize_equipment_and_consolidation(
        facility_file, equipment_file, consolidation_file, forecast_file
    )
    
    # 保存结果表3（设备方案）
    output_file1 = '/home/runner/work/uuz/uuz/result_table3_equipment.xlsx'
    equipment_schemes.to_excel(output_file1, index=False)
    print(f"\n✓ 设备方案已保存到 {output_file1}")
    print(f"方案数：{len(equipment_schemes)}")
    print("\n设备方案示例：")
    print(equipment_schemes[['center', 'scheme', 'equipment_cost', 'manual_cost', 'total_cost']].head(10))
    
    # 保存优化后的集包规则
    output_file2 = '/home/runner/work/uuz/uuz/result_table3_consolidation_optimized.xlsx'
    optimized_rules.to_excel(output_file2, index=False)
    print(f"\n✓ 优化后的集包规则已保存到 {output_file2}")
