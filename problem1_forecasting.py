"""
问题1：建立货量预测模型
根据6个月历史数据预测未来7天的小件包裹量
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sklearn.metrics import mean_absolute_error, mean_squared_error
import warnings
warnings.filterwarnings('ignore')

try:
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    from statsmodels.tsa.arima.model import ARIMA
except ImportError:
    print("提示：需要安装statsmodels库，将使用简化的指数平滑方法")

class VolumeForecaster:
    """货量预测器"""
    
    def __init__(self, volume_data):
        """
        初始化预测器
        :param volume_data: DataFrame，包含日期和货量列
        """
        self.volume_data = volume_data.copy()
        self.volume_data['日期'] = pd.to_datetime(self.volume_data['日期'])
        self.volume_data = self.volume_data.sort_values('日期')
        
    def simple_exponential_smoothing(self, alpha=0.3):
        """
        简单指数平滑
        :param alpha: 平滑参数 (0-1)
        :return: 预测值数组
        """
        volumes = self.volume_data['货量'].values
        
        if len(volumes) == 0:
            return []
        
        # 初始化
        s = [volumes[0]]
        
        # 计算平滑序列
        for i in range(1, len(volumes)):
            s_next = alpha * volumes[i] + (1 - alpha) * s[-1]
            s.append(s_next)
        
        # 预测下一步值（假设模式继续）
        predicted = s[-1]
        return predicted
    
    def weighted_moving_average(self, weights=None):
        """
        加权移动平均
        :param weights: 权重数组
        :return: 预测值
        """
        volumes = self.volume_data['货量'].values
        
        if weights is None:
            # 最近7天的数据权重更高
            weights = np.array([1, 2, 3, 4, 5, 6, 7])
            
        if len(volumes) < len(weights):
            weights = weights[-len(volumes):]
        
        recent_volumes = volumes[-len(weights):]
        weights = weights / weights.sum()  # 归一化
        
        predicted = np.sum(recent_volumes * weights)
        return predicted
    
    def predict_single_flow(self, flow_data):
        """
        预测单个流向的未来7天货量
        :param flow_data: 单个流向的历史数据DataFrame
        :return: 7个预测值
        """
        if len(flow_data) == 0:
            return [0] * 7
        
        volumes = flow_data['货量'].values
        
        # 使用多种方法的集合预测
        predictions = []
        
        # 方法1：简单指数平滑
        try:
            ses_pred = self.simple_exponential_smoothing(alpha=0.3)
            predictions.append(ses_pred)
        except:
            pass
        
        # 方法2：加权移动平均
        try:
            wma_pred = self.weighted_moving_average()
            predictions.append(wma_pred)
        except:
            pass
        
        # 方法3：最近7天的平均值
        try:
            ma7_pred = np.mean(volumes[-7:]) if len(volumes) >= 7 else np.mean(volumes)
            predictions.append(ma7_pred)
        except:
            pass
        
        # 方法4：线性趋势外推
        try:
            if len(volumes) >= 7:
                x = np.arange(len(volumes[-14:]))
                y = volumes[-14:]
                z = np.polyfit(x, y, 1)
                trend_pred = z[0] * len(volumes) + z[1]
                predictions.append(max(0, trend_pred))
        except:
            pass
        
        # 集合预测：取平均值
        if predictions:
            ensemble_pred = np.mean(predictions)
        else:
            ensemble_pred = np.mean(volumes)
        
        # 生成7天预测（假设趋势继续）
        last_value = volumes[-1]
        daily_change = (ensemble_pred - last_value) / 7 if len(predictions) > 0 else 0
        
        future_predictions = []
        for day in range(1, 8):
            pred_value = last_value + daily_change * day
            future_predictions.append(max(0, int(pred_value)))
        
        return future_predictions
    
    def forecast_all_flows(self):
        """
        为所有流向生成预测
        使用向量化操作提高性能
        """
        # 获取唯一的流向
        flows = self.volume_data[['流向ID', '首分拣', '末分拣']].drop_duplicates()
        
        predictions = []
        base_date = self.volume_data['日期'].max() + pd.Timedelta(days=1)
        
        # 提前计算所有流向的预测值
        flow_forecasts = {}
        
        for _, flow_row in flows.iterrows():
            flow_id = flow_row['流向ID']
            
            # 获取该流向的历史数据
            flow_data = self.volume_data[self.volume_data['流向ID'] == flow_id]
            volumes = flow_data['货量'].values
            
            if len(volumes) == 0:
                flow_forecasts[flow_id] = [0] * 7
                continue
            
            # 快速预测：使用加权平均
            try:
                # 最近7天的数据
                if len(volumes) >= 7:
                    recent = volumes[-7:]
                else:
                    recent = volumes
                
                # 加权平均（最近的数据权重更高）
                weights = np.arange(1, len(recent) + 1) / len(recent)
                last_pred = np.sum(recent * weights)
                
                # 趋势计算
                if len(volumes) >= 14:
                    trend = (np.mean(volumes[-7:]) - np.mean(volumes[-14:-7])) / 7
                else:
                    trend = 0
                
                # 生成7天预测
                future_preds = []
                for day in range(1, 8):
                    pred = last_pred + trend * day
                    future_preds.append(max(0, int(pred)))
                
                flow_forecasts[flow_id] = future_preds
            except:
                flow_forecasts[flow_id] = [int(np.mean(volumes))] * 7
        
        # 构建结果表
        for _, flow_row in flows.iterrows():
            flow_id = flow_row['流向ID']
            future_volumes = flow_forecasts[flow_id]
            
            for day_offset, volume in enumerate(future_volumes, 1):
                pred_date = base_date + pd.Timedelta(days=day_offset-1)
                
                predictions.append({
                    '流向ID': flow_id,
                    '首分拣': flow_row['首分拣'],
                    '末分拣': flow_row['末分拣'],
                    '日期': pred_date.strftime('%Y-%m-%d'),
                    '预测货量': volume
                })
        
        df_predictions = pd.DataFrame(predictions)
        return df_predictions

def forecast_volumes(volume_file):
    """
    主函数：从Excel读取数据并生成预测
    """
    print("读取历史货量数据...")
    df_volume = pd.read_excel(volume_file)
    
    print(f"数据包含 {len(df_volume)} 条记录")
    print(f"包含 {df_volume['流向ID'].nunique()} 个流向")
    
    # 初始化预测器
    forecaster = VolumeForecaster(df_volume)
    
    # 生成预测
    print("生成7天预测...")
    df_forecast = forecaster.forecast_all_flows()
    
    return df_forecast

if __name__ == '__main__':
    # 读取数据
    volume_file = '/home/runner/work/uuz/uuz/data/table2_volume.xlsx'
    
    # 生成预测
    df_forecast = forecast_volumes(volume_file)
    
    # 保存结果
    output_file = '/home/runner/work/uuz/uuz/result_table1_forecast.xlsx'
    df_forecast.to_excel(output_file, index=False)
    
    print(f"\n✓ 预测结果已保存到 {output_file}")
    print(f"预测数据条数：{len(df_forecast)}")
    print("\n预测结果示例：")
    print(df_forecast.head(10))
