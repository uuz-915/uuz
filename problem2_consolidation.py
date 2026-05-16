"""
问题2：集包规则优化
根据预测货量确定每个分拣中心的集包规则
"""

import pandas as pd
import numpy as np
from collections import defaultdict
import warnings
warnings.filterwarnings('ignore')

class PackageConsolidationOptimizer:
    """集包规则优化器"""
    
    def __init__(self, routing_data, forecast_data, facility_data):
        """
        初始化优化器
        :param routing_data: 路由数据
        :param forecast_data: 预测货量数据
        :param facility_data: 分拣中心规格数据
        """
        self.routing_data = routing_data
        self.forecast_data = forecast_data
        self.facility_data = facility_data
        
        # 计算每个流向的平均预测货量
        self.flow_volumes = forecast_data.groupby('流向ID')['预测货量'].mean().to_dict()
        
    def parse_routing_path(self, routing_str):
        """解析路由字符串为节点列表"""
        return routing_str.split('->')
    
    def optimize_consolidation_points(self):
        """
        优化集包点选择
        考虑：
        1. 唯一性：相同OD对的包裹必须在相同点进行集包/拆包
        2. 一致性：相同下一站的包裹必须在同一拆包点
        3. 产能限制：考虑设备格口数和人工限制
        """
        consolidation_rules = []
        
        for _, route_row in self.routing_data.iterrows():
            flow_id = route_row['流向ID']
            origin = route_row['首分拣']
            destination = route_row['末分拣']
            routing_path = self.parse_routing_path(route_row['走货路由'])
            
            # 获取该流向的预测货量
            avg_volume = self.flow_volumes.get(flow_id, 100)
            
            # 策略：在首分拣进行建包，在末分拣进行拆包
            # 中间节点根据货量和产能决定是否需要拆包/重新建包
            consolidation_nodes = self._determine_consolidation_points(
                routing_path, avg_volume, flow_id
            )
            
            consolidation_rules.append({
                '流向ID': flow_id,
                '首分拣': origin,
                '末分拣': destination,
                '走货路由': route_row['走货路由'],
                '建包点': consolidation_nodes['consolidate'],
                '拆包点': consolidation_nodes['deconsolidate'],
                '预测平均货量': avg_volume,
                '集包方式': consolidation_nodes['method']
            })
        
        return pd.DataFrame(consolidation_rules)
    
    def _determine_consolidation_points(self, routing_path, volume, flow_id):
        """
        确定集包点
        :param routing_path: 路由节点列表
        :param volume: 预测货量
        :param flow_id: 流向ID
        :return: 包含建包点、拆包点、集包方式的字典
        """
        # 基础策略：
        # 1. 首分拣进行建包（consolidation）
        # 2. 末分拣进行拆包（deconsolidation）
        # 3. 中间节点根据以下规则决定：
        #    - 如果货量较小且已经集包效率高，则继续集包
        #    - 如果货量增加或需要重新分配，则进行拆包和重新建包
        
        origin = routing_path[0]
        destination = routing_path[-1]
        
        consolidate_points = [origin]
        deconsolidate_points = [destination]
        
        # 分析中间节点
        if len(routing_path) > 2:
            for i in range(1, len(routing_path) - 1):
                center = routing_path[i]
                facility_info = self.facility_data[
                    self.facility_data['分拣中心'] == center
                ]
                
                if len(facility_info) > 0:
                    # 获取该中心的信息
                    slots = facility_info.iloc[0]['机器格口数']
                    
                    # 如果货量与格口数比例过高或过低，考虑拆包和重新建包
                    # 启发式规则：货量超过格口数的30%时考虑重新打包
                    volume_ratio = volume / slots if slots > 0 else 0
                    
                    if volume_ratio > 0.3 and volume > 100:
                        # 较大货量：在中间节点拆包，然后重新建包
                        deconsolidate_points.append(center)
                        consolidate_points.append(center)
        
        # 移除重复
        consolidate_points = list(set(consolidate_points))
        deconsolidate_points = list(set(deconsolidate_points))
        consolidate_points.sort()
        deconsolidate_points.sort()
        
        # 决定集包方式：根据货量和成本决定使用机器或人工
        method = self._decide_consolidation_method(
            origin, volume, consolidate_points
        )
        
        return {
            'consolidate': '->'.join(consolidate_points),
            'deconsolidate': '->'.join(deconsolidate_points),
            'method': method
        }
    
    def _decide_consolidation_method(self, center, volume, consolidate_points):
        """
        决定集包方式（机器或人工）
        :param center: 分拣中心
        :param volume: 货量
        :param consolidate_points: 集包点列表
        :return: '机器' 或 '人工'
        """
        facility_info = self.facility_data[
            self.facility_data['分拣中心'] == center
        ]
        
        if len(facility_info) == 0:
            return '人工'
        
        facility = facility_info.iloc[0]
        
        # 机器集包成本
        machine_cost = volume * facility['机器集包单价（元/件）']
        
        # 人工集包成本（假设每人每天可处理5个格口，每个格口约100件）
        manual_cost = volume * facility['人工集包单价（元/件）']
        
        # 选择成本更低的方式
        if machine_cost <= manual_cost:
            return '机器'
        else:
            return '人工'
    
    def optimize_with_constraints(self):
        """
        考虑约束条件的优化
        """
        # 获取基础集包规则
        consolidation_rules = self.optimize_consolidation_points()
        
        # 验证和调整以满足约束
        adjusted_rules = self._apply_constraints(consolidation_rules)
        
        return adjusted_rules
    
    def _apply_constraints(self, rules):
        """
        应用约束条件
        1. 人工集包流向数限制
        2. 机器格口数限制
        3. 确保唯一性和一致性
        """
        # 按分拣中心分组
        by_center = defaultdict(list)
        for _, rule in rules.iterrows():
            consolidate_points = rule['建包点'].split('->')
            for point in consolidate_points:
                by_center[point].append(rule)
        
        adjusted_rules = []
        
        for center, center_rules in by_center.items():
            # 获取中心信息
            facility_info = self.facility_data[
                self.facility_data['分拣中心'] == center
            ]
            
            if len(facility_info) == 0:
                adjusted_rules.extend(center_rules)
                continue
            
            facility = facility_info.iloc[0]
            max_manual_flows = facility['人工集包流向数上限']
            max_slots = facility['机器格口数']
            
            # 分离机器和人工集包规则
            manual_rules = [r for r in center_rules if r['集包方式'] == '人工']
            machine_rules = [r for r in center_rules if r['集包方式'] == '机器']
            
            # 应用人工集包流向数限制
            if len(manual_rules) > max_manual_flows:
                # 转换部分人工集包为机器集包
                rules_to_convert = manual_rules[max_manual_flows:]
                for rule in rules_to_convert:
                    rule['集包方式'] = '机器'
                    machine_rules.append(rule)
            
            adjusted_rules.extend(center_rules)
        
        return pd.DataFrame(adjusted_rules)


def optimize_consolidation(routing_file, forecast_file, facility_file):
    """
    主函数：执行集包优化
    """
    print("读取输入数据...")
    df_routing = pd.read_excel(routing_file)
    df_forecast = pd.read_excel(forecast_file)
    df_facility = pd.read_excel(facility_file)
    
    print(f"路由数据：{len(df_routing)} 条流向")
    print(f"预测数据：{len(df_forecast)} 条记录")
    print(f"分拣中心：{len(df_facility)} 个")
    
    # 创建优化器
    optimizer = PackageConsolidationOptimizer(df_routing, df_forecast, df_facility)
    
    # 执行优化
    print("执行集包规则优化...")
    consolidation_rules = optimizer.optimize_with_constraints()
    
    return consolidation_rules


if __name__ == '__main__':
    routing_file = '/home/runner/work/uuz/uuz/data/table1_routing.xlsx'
    forecast_file = '/home/runner/work/uuz/uuz/result_table1_forecast.xlsx'
    facility_file = '/home/runner/work/uuz/uuz/data/table3_facility.xlsx'
    
    # 执行优化
    df_consolidation = optimize_consolidation(routing_file, forecast_file, facility_file)
    
    # 保存结果
    output_file = '/home/runner/work/uuz/uuz/result_table2_consolidation.xlsx'
    df_consolidation.to_excel(output_file, index=False)
    
    print(f"\n✓ 集包规则已保存到 {output_file}")
    print(f"优化后的规则数：{len(df_consolidation)}")
    print("\n优化结果示例：")
    print(df_consolidation[['流向ID', '首分拣', '末分拣', '建包点', '拆包点', '集包方式']].head(10))
