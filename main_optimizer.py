"""
物流网络集包规则及设备优化 - 完整解决方案

该脚本协调执行三个问题的求解：
1. 货量预测
2. 集包规则优化
3. 设备投资决策
"""

import sys
import os
import time
from datetime import datetime

# 添加项目路径
sys.path.insert(0, '/home/runner/work/uuz/uuz')

from data_generation import save_all_data
from problem1_forecasting import forecast_volumes
from problem2_consolidation import optimize_consolidation
from problem3_equipment import optimize_equipment_and_consolidation


def print_header(title):
    """打印标题"""
    print("\n" + "="*60)
    print(f"  {title}")
    print("="*60)


def main():
    """主程序"""
    
    start_time = time.time()
    print_header("物流网络集包规则及设备优化 - 完整求解")
    print(f"开始时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 步骤0：生成数据
    print_header("步骤0：生成测试数据")
    print("生成四个附件表数据...")
    try:
        df_routing, df_volume, df_facility, df_equipment = save_all_data()
        print("✓ 数据生成完成")
    except Exception as e:
        print(f"✗ 数据生成失败：{e}")
        return False
    
    # 步骤1：货量预测
    print_header("步骤1：货量预测模型与7天预测")
    print("根据历史6个月数据预测未来7天货量...")
    try:
        volume_file = '/home/runner/work/uuz/uuz/data/table2_volume.xlsx'
        df_forecast = forecast_volumes(volume_file)
        print(f"✓ 预测完成，生成 {len(df_forecast)} 条预测数据")
        print(f"  预测结果文件：result_table1_forecast.xlsx")
    except Exception as e:
        print(f"✗ 预测失败：{e}")
        import traceback
        traceback.print_exc()
        return False
    
    # 步骤2：集包规则优化
    print_header("步骤2：集包规则优化")
    print("根据预测货量和设施约束确定集包规则...")
    try:
        routing_file = '/home/runner/work/uuz/uuz/data/table1_routing.xlsx'
        forecast_file = '/home/runner/work/uuz/uuz/result_table1_forecast.xlsx'
        facility_file = '/home/runner/work/uuz/uuz/data/table3_facility.xlsx'
        
        df_consolidation = optimize_consolidation(
            routing_file, forecast_file, facility_file
        )
        print(f"✓ 优化完成，生成 {len(df_consolidation)} 条集包规则")
        print(f"  集包规则文件：result_table2_consolidation.xlsx")
    except Exception as e:
        print(f"✗ 集包规则优化失败：{e}")
        import traceback
        traceback.print_exc()
        return False
    
    # 步骤3：设备投资决策与1年优化
    print_header("步骤3：设备投资决策与1年优化")
    print("考虑15%年增长率，优化设备购置和集包规则...")
    try:
        equipment_file = '/home/runner/work/uuz/uuz/data/table4_equipment.xlsx'
        consolidation_file = '/home/runner/work/uuz/uuz/result_table2_consolidation.xlsx'
        
        equipment_schemes, optimized_rules = optimize_equipment_and_consolidation(
            facility_file, equipment_file, consolidation_file, forecast_file
        )
        
        print(f"✓ 设备优化完成")
        print(f"  设备方案文件：result_table3_equipment.xlsx")
        print(f"  优化集包规则文件：result_table3_consolidation_optimized.xlsx")
    except Exception as e:
        print(f"✗ 设备优化失败：{e}")
        import traceback
        traceback.print_exc()
        return False
    
    # 汇总报告
    print_header("优化结果汇总")
    
    print("\n【问题1：货量预测】")
    print(f"  - 预测流向数：{df_forecast['流向ID'].nunique()}")
    print(f"  - 预测天数：7天")
    print(f"  - 总预测条数：{len(df_forecast)}")
    
    print("\n【问题2：集包规则优化】")
    print(f"  - 优化流向数：{len(df_consolidation)}")
    print(f"  - 机器集包规则：{(df_consolidation['集包方式']=='机器').sum()}")
    print(f"  - 人工集包规则：{(df_consolidation['集包方式']=='人工').sum()}")
    
    print("\n【问题3：设备投资决策】")
    print(f"  - 分拣中心数：{len(equipment_schemes)}")
    print(f"  - 总设备投资（万元）：{equipment_schemes['equipment_cost'].sum()/10000:.2f}")
    print(f"  - 年人工成本总计（元）：{equipment_schemes['manual_cost'].sum():.0f}")
    print(f"  - 年总成本（元）：{equipment_schemes['total_cost'].sum():.0f}")
    
    # 计算统计数据
    print("\n【关键指标统计】")
    total_annual_volume = equipment_schemes['annual_volume'].sum()
    total_annual_cost = equipment_schemes['total_cost'].sum()
    cost_per_piece = total_annual_cost / total_annual_volume if total_annual_volume > 0 else 0
    
    print(f"  - 全网年处理量：{total_annual_volume:,.0f} 件")
    print(f"  - 全网年总成本：{total_annual_cost:,.0f} 元")
    print(f"  - 单件成本：{cost_per_piece:.4f} 元/件")
    
    # 设备配置分析
    print("\n【设备配置统计】")
    equipment_summary = equipment_schemes.groupby('scheme').size()
    for scheme, count in equipment_summary.items():
        avg_cost = equipment_schemes[equipment_schemes['scheme']==scheme]['total_cost'].mean()
        print(f"  - {scheme}：{count} 个中心，平均年成本 {avg_cost:,.0f} 元")
    
    # 完成统计
    end_time = time.time()
    elapsed_time = end_time - start_time
    
    print_header("求解完成")
    print(f"总耗时：{elapsed_time:.2f} 秒")
    print(f"结束时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    print("\n【输出文件清单】")
    print("  1. result_table1_forecast.xlsx       - 问题1：7天货量预测")
    print("  2. result_table2_consolidation.xlsx  - 问题2：集包规则优化")
    print("  3. result_table3_equipment.xlsx      - 问题3：设备投资方案")
    print("  4. result_table3_consolidation_optimized.xlsx - 问题3：优化集包规则")
    
    return True


if __name__ == '__main__':
    try:
        success = main()
        if success:
            print("\n✓ 所有问题求解成功！")
            sys.exit(0)
        else:
            print("\n✗ 求解过程中出现错误")
            sys.exit(1)
    except Exception as e:
        print(f"\n✗ 程序异常：{e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
