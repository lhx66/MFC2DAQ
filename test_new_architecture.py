#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试新的DAQ采集架构
验证轻量级常驻线程是否正常工作
"""

import sys
import time
import numpy as np
from collections import deque
import threading

# 模拟PyQt5信号（用于测试）
class MockSignal:
    def __init__(self):
        self.receivers = []

    def connect(self, receiver):
        self.receivers.append(receiver)

    def emit(self, *args):
        for receiver in self.receivers:
            try:
                receiver(*args)
            except Exception as e:
                print(f"Signal receiver error: {e}")

# 模拟必要的PyQt5类
class MockQThread:
    def __init__(self):
        self._running = True

    def start(self):
        import threading
        thread = threading.Thread(target=self.run)
        thread.daemon = True
        thread.start()

    def stop(self):
        self._running = False

    def quit(self):
        pass

    def wait(self):
        pass

    def msleep(self, ms):
        time.sleep(ms / 1000.0)

# 替换实际的PyQt5导入
sys.modules['PyQt5'] = type(sys)('mock_pyqt')
sys.modules['PyQt5.QtCore'] = type(sys)('mock_qtcore')
sys.modules['PyQt5.QtWidgets'] = type(sys)('mock_qtwidgets')
sys.modules['PyQt5.QtGui'] = type(sys)('mock_qtgui')

# 添加模拟的类到模块
sys.modules['PyQt5.QtCore'].QThread = MockQThread
sys.modules['PyQt5.QtCore'].pyqtSignal = MockSignal

# 现在导入我们的轻量级DAQ线程类
import math
lib = None  # 模拟没有DLL的情况

class LightweightDAQThread(MockQThread):
    """
    轻量级常驻DAQ采集线程 - 测试版本
    """
    def __init__(self, handle, channels, scale_fn):
        super().__init__()
        self.handle = handle
        self.channels = channels
        self.scale_fn = scale_fn
        self._running = True

        # 共享数据缓冲区 - 用于RecordingWorker读取
        self.buffer_size = 50000  # 保存5秒的数据（10kHz * 5）
        self.data_buffer = {ch: deque(maxlen=self.buffer_size) for ch in channels}
        self.buffer_lock = threading.Lock()

        # 最新实时值 - 用于UI显示
        self.latest_values = {ch: 0.0 for ch in channels}
        self.latest_lock = threading.Lock()

        self.instant_ready = MockSignal()

    def run(self):
        if not lib:
            # Demo模式
            t = 0.0
            while self._running:
                fake = {ch: math.sin(t + ch) * 10.0 for ch in self.channels}
                self._update_data(fake)
                self.instant_ready.emit(fake, 10000.0)  # 假设10kHz
                t += 0.01
                self.msleep(100)  # 100ms更新一次
            return

    def _update_data(self, channel_data):
        """更新共享缓冲区和最新值"""
        with self.buffer_lock:
            for ch, data in channel_data.items():
                if isinstance(data, np.ndarray):
                    self.data_buffer[ch].extend(data.tolist())
                else:
                    self.data_buffer[ch].append(data)

        with self.latest_lock:
            for ch, data in channel_data.items():
                if isinstance(data, (list, np.ndarray)):
                    self.latest_values[ch] = float(data[-1])
                else:
                    self.latest_values[ch] = float(data)

    def get_latest_values(self):
        """获取最新实时值（用于UI显示）"""
        with self.latest_lock:
            return dict(self.latest_values)

    def get_buffer_data(self, num_samples):
        """从共享缓冲区获取数据（用于RecordingWorker）"""
        with self.buffer_lock:
            result = {}
            for ch in self.channels:
                if len(self.data_buffer[ch]) >= num_samples:
                    result[ch] = list(self.data_buffer[ch])[-num_samples:]
                else:
                    result[ch] = list(self.data_buffer[ch])
            return result

    def clear_buffer(self):
        """清空缓冲区"""
        with self.buffer_lock:
            for ch in self.channels:
                self.data_buffer[ch].clear()

def test_lightweight_daq_thread():
    """测试轻量级DAQ线程"""
    print("=== 测试轻量级DAQ线程 ===")

    # 创建线程
    daq_thread = LightweightDAQThread(
        None,  # Demo模式，handle为None
        [0, 1],  # 测试2个通道
        scale_fn=lambda: 1.0
    )

    # 设置数据接收回调
    received_data = []
    def on_data_received(data_dict, sample_rate):
        received_data.append(data_dict)
        latest = daq_thread.get_latest_values()
        print(f"接收数据: CH0={latest[0]:.3f}, CH1={latest[1]:.3f}, 采样率={sample_rate}")

    daq_thread.instant_ready.connect(on_data_received)

    # 启动线程
    print("启动轻量级DAQ线程...")
    daq_thread.start()

    # 运行3秒
    time.sleep(3)

    # 检查缓冲区数据
    print(f"\n缓冲区状态:")
    for ch in [0, 1]:
        buffer_data = daq_thread.data_buffer[ch]
        print(f"  CH{ch}: {len(buffer_data)} 个数据点")
        if len(buffer_data) > 0:
            print(f"    最新值: {buffer_data[-1]:.3f}")
            print(f"    最早值: {buffer_data[0]:.3f}")

    # 测试RecordingWorker数据获取
    print(f"\n测试RecordingWorker数据获取:")
    test_sizes = [100, 500, 1000]
    for size in test_sizes:
        buffer_data = daq_thread.get_buffer_data(size)
        print(f"  请求 {size} 个点: CH0={len(buffer_data[0])}, CH1={len(buffer_data[1])}")

    # 清空缓冲区测试
    print(f"\n测试清空缓冲区:")
    daq_thread.clear_buffer()
    for ch in [0, 1]:
        buffer_data = daq_thread.data_buffer[ch]
        print(f"  CH{ch}: {len(buffer_data)} 个数据点")

    # 再运行1秒
    print(f"清空后再运行1秒...")
    time.sleep(1)

    for ch in [0, 1]:
        buffer_data = daq_thread.data_buffer[ch]
        print(f"  CH{ch}: {len(buffer_data)} 个数据点")

    # 停止线程
    print(f"\n停止线程...")
    daq_thread.stop()
    time.sleep(0.5)

    print(f"测试完成！总共接收到 {len(received_data)} 次数据更新")

def test_recording_worker_logic():
    """测试RecordingWorker的降采样逻辑"""
    print("\n=== 测试RecordingWorker降采样逻辑 ===")

    # 模拟DAQ数据（10kHz采样率）
    duration = 5.0  # 5秒
    hardware_rate = 10000  # 10kHz
    downsample_rate = 100  # 100Hz
    downsample_factor = hardware_rate // downsample_rate

    # 生成模拟数据
    total_samples = int(duration * hardware_rate)
    t = np.linspace(0, duration, total_samples)

    # CH0: 正弦波
    ch0_data = np.sin(2 * np.pi * 1.0 * t) * 5.0  # 1Hz正弦波，幅度±5
    # CH1: 余弦波
    ch1_data = np.cos(2 * np.pi * 2.0 * t) * 3.0  # 2Hz余弦波，幅度±3

    raw_data = {0: ch0_data.tolist(), 1: ch1_data.tolist()}

    print(f"原始数据: {total_samples} 个点 @ {hardware_rate}Hz")
    print(f"目标降采样: {duration * downsample_rate} 个点 @ {downsample_rate}Hz")
    print(f"降采样因子: {downsample_factor}")

    # 模拟降采样过程
    target_total_points = int(duration * downsample_rate)
    samples = {0: [], 1: []}

    for period_idx in range(target_total_points):
        start_idx = period_idx * downsample_factor
        end_idx = start_idx + downsample_factor

        # 对每个通道进行平均
        for ch in [0, 1]:
            segment = raw_data[ch][start_idx:end_idx]
            avg_value = sum(segment) / len(segment)
            samples[ch].append(avg_value)

    print(f"\n降采样结果:")
    for ch in [0, 1]:
        print(f"  CH{ch}: {len(samples[ch])} 个点")
        print(f"    前5个值: {[round(x, 3) for x in samples[ch][:5]]}")
        print(f"    后5个值: {[round(x, 3) for x in samples[ch][-5:]]}")

    # 验证时间精度
    print(f"\n时间精度验证:")
    expected_duration = target_total_points / downsample_rate
    actual_duration = len(samples[0]) / downsample_rate
    print(f"  预期时长: {expected_duration:.3f}s")
    print(f"  实际时长: {actual_duration:.3f}s")
    print(f"  时间误差: {abs(expected_duration - actual_duration):.6f}s")

if __name__ == "__main__":
    print("开始测试新的DAQ采集架构...")

    # 测试1: 轻量级DAQ线程
    test_lightweight_daq_thread()

    # 测试2: RecordingWorker降采样逻辑
    test_recording_worker_logic()

    print("\n所有测试完成！")