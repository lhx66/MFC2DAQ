# modular_control_full_features.py
# 完整版本：带删除/克隆/箭头/执行高亮/连线编号/工具栏/多选等
import sys, os, math, ctypes, struct, time, threading, uuid
from datetime import datetime
from collections import deque

import numpy as np
import pandas as pd

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox, QDoubleSpinBox, QGroupBox,
    QGridLayout, QStatusBar, QMessageBox, QGraphicsView, QGraphicsScene,
    QGraphicsItem, QStyleFactory, QDialog, QDialogButtonBox, QFormLayout,
    QSpinBox, QLineEdit, QMenu, QAction, QToolBar, QScrollArea
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QRectF, QPointF
from PyQt5.QtGui import QPainter, QColor, QFont, QPen, QBrush, QPolygonF, QPalette, QLinearGradient, QPainterPath

# Optional DAQ dll (if present)
# FIX: 支持PyInstaller打包后的路径
def get_resource_path(relative_path):
    """获取资源文件的绝对路径，支持打包和开发环境"""
    try:
        # PyInstaller创建的临时目录
        base_path = sys._MEIPASS
    except Exception:
        # 开发环境下使用当前目录
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

try:
    dll_path = get_resource_path("libdaq-2.0.0.dll")
    lib = ctypes.WinDLL(dll_path)
except Exception:
    lib = None

if lib:
    lib.DAQ122_New.restype = ctypes.c_void_p
    lib.DAQ122_Delete.argtypes = (ctypes.c_void_p,)
    lib.DAQ122_InitializeDevice.argtypes = (ctypes.c_void_p,)
    lib.DAQ122_InitializeDevice.restype = ctypes.c_bool
    lib.DAQ122_ConnectedDevice.argtypes = (ctypes.c_void_p,)
    lib.DAQ122_ConnectedDevice.restype = ctypes.c_bool
    lib.DAQ122_ConfigureSamplingParameters.argtypes = (ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32)
    lib.DAQ122_ConfigureSamplingParameters.restype = ctypes.c_bool
    lib.DAQ122_StartCollection.argtypes = (ctypes.c_void_p,)
    lib.DAQ122_StartCollection.restype = ctypes.c_bool
    lib.DAQ122_StopCollection.argtypes = (ctypes.c_void_p,)
    lib.DAQ122_ADCDataBufferIsValid.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
    lib.DAQ122_ADCDataBufferIsValid.restype = ctypes.c_bool
    lib.DAQ122_ConfigADCChannel.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
    lib.DAQ122_ConfigADCChannel.restype = ctypes.c_bool
    lib.DAQ122_TryReadData.argtypes = (
        ctypes.c_void_p, ctypes.c_uint8,
        ctypes.POINTER(ctypes.c_double), ctypes.c_uint32, ctypes.c_uint32
    )
    lib.DAQ122_TryReadData.restype = ctypes.c_bool

# Minimal MFC helpers (same encoding as before)
def crc16_modbus(data: bytes) -> bytes:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return bytes([crc & 0xFF, (crc >> 8) & 0xFF])

def bytes_to_float_3412(data: bytes) -> float:
    if len(data) != 4:
        return 0.0
    reordered = bytes([data[2], data[3], data[0], data[1]])
    return struct.unpack('>f', reordered)[0]

def float_to_bytes_3412(value: float) -> bytes:
    ieee_bytes = struct.pack('>f', value)
    return bytes([ieee_bytes[2], ieee_bytes[3], ieee_bytes[0], ieee_bytes[1]])

class MFCCommand:
    @staticmethod
    def read_flow(address):
        cmd = bytes([address, 0x03, 0x00, 0x10, 0x00, 0x02])
        return cmd + crc16_modbus(cmd)
    @staticmethod
    def set_flow(address, value):
        cmd = bytes([address, 0x10, 0x00, 0x6A, 0x00, 0x02, 0x04])
        cmd += float_to_bytes_3412(value)
        return cmd + crc16_modbus(cmd)

# try import pyserial
try:
    import serial, serial.tools.list_ports
except Exception:
    serial = None

class LightweightDAQThread(QThread):
    """
    轻量级常驻DAQ采集线程 - 统一数据源
    参考官方DEMO实现，提供实时数据给UI和RecordingWorker
    """
    instant_ready = pyqtSignal(dict, float)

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

        # 参考官方DEMO：常驻数据读取
        storage_depth = 1000  # 每次读取1000个点（0.1秒的数据）

        while self._running:
            if not self.handle:
                self.msleep(100)
                continue

            try:
                # 参考官方DEMO：检查数据是否准备好
                if not lib.DAQ122_ADCDataBufferIsValid(self.handle, ctypes.c_uint32(storage_depth)):
                    self.msleep(50)  # 短暂等待
                    continue

                # 读取所有通道的数据
                channel_data = {}
                read_success = True

                for ch in self.channels:
                    buf = (ctypes.c_double * storage_depth)()
                    success = lib.DAQ122_TryReadData(
                        self.handle,
                        ctypes.c_uint8(ch),
                        buf,
                        ctypes.c_uint32(storage_depth),
                        ctypes.c_uint32(500)  # 500ms超时
                    )

                    if success:
                        arr = np.frombuffer(buf, count=storage_depth, dtype=np.float64)
                        scaled = arr * self.scale_fn()
                        channel_data[ch] = scaled
                    else:
                        read_success = False
                        break

                if read_success:
                    # 更新共享缓冲区和最新值
                    self._update_data(channel_data)

                    # 发送信号更新UI（只发送最新值）
                    latest = self.get_latest_values()
                    if latest:
                        self.instant_ready.emit(latest, 10000.0)

            except Exception as e:
                print(f"[LightweightDAQThread] Error: {e}")
                pass

            # 参考官方DEMO：轻量级间隔
            self.msleep(100)  # 100ms读取一次

    def _update_data(self, channel_data):
        """更新共享缓冲区和最新值"""
        with self.buffer_lock:
            for ch, data in channel_data.items():
                self.data_buffer[ch].extend(data.tolist())

        with self.latest_lock:
            for ch, data in channel_data.items():
                if len(data) > 0:
                    self.latest_values[ch] = float(data[-1])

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

    def stop(self):
        self._running = False
        self.quit()
        self.wait()

class SerialWorker(QThread):
    data_received = pyqtSignal(int, float)
    error_occurred = pyqtSignal(str)
    def __init__(self):
        super().__init__()
        self.serial_port = None
        self.running = False
        self.addresses = [1,2]
        self.poll_interval = 0.2
        self.command_queue = []
        self.queue_lock = threading.Lock()  # FIX: 添加线程锁
    def set_serial_port(self, port):
        self.serial_port = port
    def set_addresses(self, a1, a2):
        self.addresses = [a1, a2]
    def _send_bytes_wait(self, cmd, expected_len=9, max_retries=3):
        if not self.serial_port or not getattr(self.serial_port, "is_open", True):
            return False, b''
        for attempt in range(max_retries):
            try:
                self.serial_port.reset_input_buffer()
                self.serial_port.write(cmd)
                timeout = 0.1
                start = time.time()
                resp = b''
                while time.time() - start < timeout:
                    if expected_len:
                        if self.serial_port.in_waiting >= expected_len:
                            resp = self.serial_port.read(expected_len); break
                    else:
                        if self.serial_port.in_waiting > 0:
                            time.sleep(0.01)
                            resp = self.serial_port.read(self.serial_port.in_waiting)
                            break
                    time.sleep(0.01)
                if resp:
                    return True, resp
            except Exception:
                pass
            time.sleep(0.03)
        return False, b''
    def run(self):
        self.running = True
        channel = 0
        while self.running:
            if self.serial_port and getattr(self.serial_port, "is_open", True):
                # FIX: 使用线程锁保护队列访问
                with self.queue_lock:
                    has_job = len(self.command_queue) > 0
                    job = self.command_queue.pop(0) if has_job else None
                if job:
                    success, resp = self._send_bytes_wait(job['cmd'], expected_len=8)
                    cb = job.get('callback')
                    try:
                        if cb: cb(success, resp)
                    except: pass
                    time.sleep(0.05); continue
                addr = self.addresses[channel]
                cmd = MFCCommand.read_flow(addr)
                success, resp = self._send_bytes_wait(cmd, expected_len=9)
                if success and len(resp) >= 9 and resp[0] == addr and resp[1] == 0x03:
                    val = bytes_to_float_3412(resp[3:7])
                    self.data_received.emit(channel, val)
                channel = (channel + 1) % 2
                time.sleep(self.poll_interval)
            else:
                time.sleep(0.1)
    def stop(self):
        self.running = False
        self.wait()


# Graphics nodes and canvas
class Port:
    def __init__(self, owner, name, port_type='out'):
        self.owner = owner; self.name = name; self.port_type = port_type

class NodeItem(QGraphicsItem):
    Width = 260; Height = 120
    def __init__(self, title, node_type, scene, app_refs):
        super().__init__()
        self.uid = uuid.uuid4().hex
        self.title = title; self.node_type = node_type; self.scene = scene; self.app = app_refs
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemSendsGeometryChanges)
        self.rect = QRectF(0,0,self.Width,self.Height)
        self.ports = [Port(self,'out','out'), Port(self,'in','in')]
        self.progress = 0.0
        self.is_executing = False
        if self.node_type == 'mfc':
            self.setpoint = 0.0; self.address = 1
        elif self.node_type == 'daq_rec':
            self.duration = 5.0; self.filename = "record"; self.threshold = 0.0
        elif self.node_type == 'wait':
            self.duration = 1.0
    def boundingRect(self):
        return self.rect.adjusted(-4,-4,4,4)
    def paint(self, painter, option, widget):
        painter.setRenderHint(QPainter.Antialiasing)

        # 背景渐变色
        bg_gradient = QLinearGradient(0, 0, 0, self.rect.height())
        if self.isSelected():
            bg_gradient.setColorAt(0, QColor(70, 85, 110))
            bg_gradient.setColorAt(1, QColor(50, 65, 90))
        else:
            bg_gradient.setColorAt(0, QColor(60, 63, 68))
            bg_gradient.setColorAt(1, QColor(50, 53, 58))

        painter.setBrush(QBrush(bg_gradient))

        # 边框颜色 - 执行时高亮
        if self.is_executing:
            border_col = QColor(0, 200, 100)
            border_width = 3
        else:
            border_col = QColor(80, 85, 90)
            border_width = 2

        painter.setPen(QPen(border_col, border_width))
        painter.drawRoundedRect(self.rect, 8, 8)

        # 进度条
        if self.progress > 0.0005:
            bar_h = 10; margin = 8; total_w = self.rect.width() - margin*2
            w = max(6, total_w * self.progress)
            r_bg = QRectF(margin, self.rect.height() - bar_h - 8, total_w, bar_h)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(QColor(50, 150, 250, 100)))
            painter.drawRoundedRect(r_bg, 5, 5)

            r_fill = QRectF(margin, self.rect.height() - bar_h - 8, w, bar_h)
            prog_gradient = QLinearGradient(margin, 0, margin + w, 0)
            prog_gradient.setColorAt(0, QColor(50, 150, 250))
            prog_gradient.setColorAt(1, QColor(80, 180, 255))
            painter.setBrush(QBrush(prog_gradient))
            painter.drawRoundedRect(r_fill, 5, 5)

            painter.setPen(QPen(Qt.white))
            painter.setFont(QFont("Arial", 8, QFont.Bold))
            painter.drawText(r_bg, Qt.AlignCenter, f"{int(self.progress*100)}%")

        # 标题
        painter.setPen(QPen(Qt.white))
        painter.setFont(QFont("Arial", 11, QFont.Bold))
        painter.drawText(12, 24, self.title)

        # 分隔线
        painter.setPen(QPen(QColor(100, 105, 110), 1))
        painter.drawLine(QPointF(10, 32), QPointF(self.rect.width()-10, 32))

        # 详细信息
        painter.setFont(QFont("Arial", 9))
        painter.setPen(QPen(QColor(200, 200, 200)))
        if self.node_type == 'mfc':
            painter.drawText(12, 52, f"地址: {self.address}")
            painter.setPen(QPen(QColor(100, 200, 255)))
            painter.setFont(QFont("Arial", 10, QFont.Bold))
            painter.drawText(12, 72, f"设定: {self.setpoint:.3f} SCCM")
        elif self.node_type == 'daq_rec':
            elapsed = self.progress * self.duration
            sample_rate = getattr(self, 'sample_rate', 100.0)  # FIX: 获取采样率
            painter.drawText(12, 52, f"时长: {self.duration:.1f} s")
            painter.drawText(12, 68, f"采样率: {sample_rate:.0f} Hz")  # FIX: 显示采样率
            painter.drawText(12, 84, f"文件: {self.filename}")
            if self.progress > 0.001:
                painter.setPen(QPen(QColor(255, 200, 100)))
                painter.drawText(12, 100, f"进度: {elapsed:.1f}s / {self.duration:.1f}s")
        elif self.node_type == 'wait':
            elapsed = self.progress * self.duration
            painter.drawText(12, 52, f"等待时长: {self.duration:.1f} s")
            painter.setPen(QPen(QColor(255, 200, 100)))
            painter.drawText(12, 72, f"{elapsed:.1f}s / {self.duration:.1f}s")

        # 连接点 - 使用更醒目的颜色
        port_color = QColor(100, 200, 255)
        painter.setBrush(QBrush(port_color))
        painter.setPen(QPen(QColor(80, 180, 235), 2))
        painter.drawEllipse(QRectF(-8, self.rect.height()/2 - 8, 16, 16))
        painter.drawEllipse(QRectF(self.rect.width()-8, self.rect.height()/2 - 8, 16, 16))
    def mouseDoubleClickEvent(self, event):
        self.app['main'].edit_node(self); super().mouseDoubleClickEvent(event)
    def contextMenuEvent(self, event):
        menu = QMenu()
        act_edit = QAction("Edit", menu); act_del = QAction("Delete", menu); act_clone = QAction("Clone", menu)
        menu.addAction(act_edit); menu.addAction(act_clone); menu.addSeparator(); menu.addAction(act_del)
        act_edit.triggered.connect(lambda: self.app['main'].edit_node(self))
        act_del.triggered.connect(lambda: self.app['main'].delete_node(self))
        act_clone.triggered.connect(lambda: self.app['main'].clone_node(self))
        menu.exec_(event.screenPos())
    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange:
            self.scene.update()
        return super().itemChange(change, value)
    def set_progress(self, frac):
        self.progress = max(0.0, min(1.0, float(frac))); self.scene.update()

class CanvasView(QGraphicsView):
    def __init__(self, main_ref):
        super().__init__()
        self.main = main_ref
        self.scene = QGraphicsScene(self); self.setScene(self.scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setBackgroundBrush(QColor(30,33,38))
        self.nodes = []; self.connections = []
        self.connecting = None
        self.setSceneRect(0,0,1600,1200)
        self.exec_order_map = {}  # (src_uid,dst_uid) -> order int
        self.setDragMode(QGraphicsView.RubberBandDrag)
    def add_node(self, node, pos=None):
        if pos: node.setPos(pos)
        else: node.setPos(40 + len(self.nodes)*12, 40 + len(self.nodes)*12)
        self.scene.addItem(node); self.nodes.append(node); self.main.register_node(node); self.scene.update()
    def mousePressEvent(self, event):
        """处理鼠标点击 - 优化连接逻辑"""
        pos = self.mapToScene(event.pos())
        item = self.scene.itemAt(pos, self.transform())

        if isinstance(item, NodeItem):
            local = item.mapFromScene(pos)
            w = item.rect.width()
            h = item.rect.height()

            # 调整连接点的检测区域
            left_rect = QRectF(-8, h/2 - 8, 16, 16)
            right_rect = QRectF(w-8, h/2 - 8, 16, 16)

            # 点击右侧输出点开始连接
            if right_rect.contains(local):
                self.connecting = (item, 0)
                self.setCursor(Qt.CrossCursor)
                return

            # 点击左侧输入点完成连接
            if left_rect.contains(local) and self.connecting:
                src_node, src_idx = self.connecting
                dst_node = item
                dst_idx = 1

                if src_node is not dst_node:
                    # 检查是否已存在连接
                    existing = any(p_out.owner == src_node and p_in.owner == dst_node
                                 for p_out, p_in in self.connections)
                    if not existing:
                        self.connections.append((src_node.ports[src_idx], dst_node.ports[dst_idx]))
                        self.main.status.showMessage(f"已连接 {src_node.title} -> {dst_node.title}", 2000)

                self.connecting = None
                self.setCursor(Qt.ArrowCursor)
                self.scene.update()
                return

        # 点击空白区域取消连接模式
        if self.connecting:
            self.connecting = None
            self.setCursor(Qt.ArrowCursor)
            self.scene.update()

        super().mousePressEvent(event)
    def drawForeground(self, painter, rect):
        painter.setRenderHint(QPainter.Antialiasing)

        # 绘制贝塞尔曲线连接
        pen = QPen(QColor(100, 180, 255), 3)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)

        for p_out, p_in in self.connections:
            n1 = p_out.owner; n2 = p_in.owner
            p1 = n1.mapToScene(n1.rect.width(), n1.rect.height()/2)
            p2 = n2.mapToScene(0, n2.rect.height()/2)

            # 使用贝塞尔曲线使连接更流畅
            path = QPainterPath(p1)
            dx = abs(p2.x() - p1.x())
            ctrl_offset = min(dx * 0.5, 80)

            ctrl1 = QPointF(p1.x() + ctrl_offset, p1.y())
            ctrl2 = QPointF(p2.x() - ctrl_offset, p2.y())
            path.cubicTo(ctrl1, ctrl2, p2)

            painter.drawPath(path)
            self._draw_arrowhead(painter, p1, p2)

            # 绘制执行顺序标号
            key = (n1.uid, n2.uid)
            if key in getattr(self, 'exec_order_map', {}):
                num = self.exec_order_map[key]
                mid = QPointF((p1.x()+p2.x())/2, (p1.y()+p2.y())/2)

                # 绘制圆形背景
                painter.setPen(Qt.NoPen)
                painter.setBrush(QBrush(QColor(0, 122, 255)))
                painter.drawEllipse(mid, 12, 12)

                # 绘制数字
                painter.setPen(QPen(Qt.white))
                painter.setFont(QFont("Arial", 10, QFont.Bold))
                painter.drawText(QRectF(mid.x()-12, mid.y()-12, 24, 24), Qt.AlignCenter, str(num))

        # 绘制正在连接的线
        if self.connecting:
            src_node, _ = self.connecting
            p1 = src_node.mapToScene(src_node.rect.width(), src_node.rect.height()/2)
            cursor_scene = self.mapToScene(self.mapFromGlobal(QApplication.instance().desktop().cursor().pos()))

            pen = QPen(QColor(200, 200, 200), 3, Qt.DashLine)
            painter.setPen(pen)

            path = QPainterPath(p1)
            dx = abs(cursor_scene.x() - p1.x())
            ctrl_offset = min(dx * 0.5, 80)
            ctrl1 = QPointF(p1.x() + ctrl_offset, p1.y())
            ctrl2 = QPointF(cursor_scene.x() - ctrl_offset, cursor_scene.y())
            path.cubicTo(ctrl1, ctrl2, cursor_scene)

            painter.drawPath(path)
            self._draw_arrowhead(painter, p1, cursor_scene)
    def _draw_arrowhead(self, painter, p1, p2):
        """绘制箭头"""
        v = p2 - p1
        dist = math.hypot(v.x(), v.y())
        if dist < 1e-6:
            return

        ux, uy = v.x()/dist, v.y()/dist
        arrow_len = 12.0
        arrow_width = 8.0

        back = QPointF(p2.x() - ux * 10.0, p2.y() - uy * 10.0)
        left = QPointF(back.x() - uy * (arrow_width/2) - ux * arrow_len,
                      back.y() + ux * (arrow_width/2) - uy * arrow_len)
        right = QPointF(back.x() + uy * (arrow_width/2) - ux * arrow_len,
                       back.y() - ux * (arrow_width/2) - uy * arrow_len)

        poly = QPolygonF([p2, left, right])
        painter.setBrush(QBrush(QColor(100, 180, 255)))
        painter.setPen(Qt.NoPen)
        painter.drawPolygon(poly)
    def get_connected_sources(self, node):
        res = []
        for p_out, p_in in self.connections:
            if p_in.owner is node: res.append(p_out.owner)
        return res
    def get_graph_edges(self):
        nodes = list(self.nodes); adj = {n: [] for n in nodes}; indeg = {n: 0 for n in nodes}
        for p_out, p_in in self.connections:
            src = p_out.owner; dst = p_in.owner; adj[src].append(dst); indeg[dst] += 1
        return adj, indeg
    def remove_connections_for_node(self, node):
        new_conns = []
        for p_out, p_in in self.connections:
            if p_out.owner is node or p_in.owner is node: continue
            new_conns.append((p_out, p_in))
        self.connections = new_conns; self.scene.update()
    def clear_all(self):
        for n in list(self.nodes):
            try: self.scene.removeItem(n)
            except: pass
        self.nodes = []; self.connections = []; self.exec_order_map = {}; self.scene.update()

class RecordingWorker(QThread):
    progress = pyqtSignal(str, float)
    finished = pyqtSignal(str, str)
    started = pyqtSignal(str)

    def __init__(self, node_uid, node_ref, main_ref, sample_rate=100.0):
        super().__init__()
        self.node_uid = node_uid
        self.node_ref = node_ref
        self.main = main_ref
        self.sample_rate = sample_rate
        self._running = True

    def run(self):
        try:
            dur = getattr(self.node_ref, 'duration', 5.0)
            threshold = getattr(self.node_ref, 'threshold', 0.0)

            # 从主窗口获取降采样频率
            downsample_rate = self.main.cmb_downsample_rate.currentData()
            hardware_rate = 10000  # 硬件固定10kHz
            downsample_factor = hardware_rate // downsample_rate

            # 阈值监控变量
            threshold_triggered = False
            threshold_time = None
            last_mfc1_value = 0.0

            # 读取初始MFC1流量
            with self.main.mfc_data_lock:
                last_mfc1_value = self.main.mfc_data.get(0, 0.0)

            # 发出started信号
            self.started.emit(self.node_uid)

            # 方案1改进：使用统一数据源，但从共享缓冲区读取数据进行降采样
            # 1. 清空共享缓冲区，确保从当前时刻开始记录
            if self.main.daq_thread:
                self.main.daq_thread.clear_buffer()

            # 2. 计算需要的数据点数
            target_total_points = int(dur * downsample_rate)
            samples = {0: [], 1: []}  # 只记录CH0和CH1
            total_downsampled = 0

            # 3. 记录开始时间（用于精确时间控制）
            start_time = time.time()

            print(f"[RecordingWorker] 开始记录: {dur}s @ {downsample_rate}Hz (降采样因子: {downsample_factor})")

            # 4. 循环从共享缓冲区读取数据并进行降采样
            while total_downsampled < target_total_points and self._running:
                # 计算本次需要读取多少原始数据点
                remaining_points = target_total_points - total_downsampled
                current_periods = min(10, remaining_points)  # 每次处理10个降采样周期
                current_raw_size = downsample_factor * current_periods

                # 从轻量级DAQ线程的共享缓冲区获取数据
                if self.main.daq_thread:
                    raw_data = self.main.daq_thread.get_buffer_data(current_raw_size)
                else:
                    # 没有DAQ线程，使用假数据
                    import math
                    current_time = time.time() - start_time
                    raw_data = {}
                    for ch in [0, 1]:
                        t = current_time + np.arange(current_raw_size) / hardware_rate
                        raw_data[ch] = (math.sin(t + ch * 0.5) * 10.0 + ch * 2.0).tolist()

                # 检查是否有足够的数据
                if all(len(raw_data.get(ch, [])) >= current_raw_size for ch in samples.keys()):
                    # 数据足够，进行降采样处理
                    for period_idx in range(current_periods):
                        start_idx = period_idx * downsample_factor
                        end_idx = start_idx + downsample_factor

                        # 对每个通道进行平均降采样
                        for ch in samples.keys():
                            segment = raw_data[ch][start_idx:end_idx]
                            if len(segment) > 0:
                                avg_value = sum(segment) / len(segment)
                                samples[ch].append(avg_value)

                    total_downsampled += current_periods
                    progress = total_downsampled / target_total_points
                    self.progress.emit(self.node_uid, progress)

                    # 检测阈值触发
                    if not threshold_triggered and threshold > 0.0:
                        with self.main.mfc_data_lock:
                            current_mfc1_value = self.main.mfc_data.get(0, 0.0)

                        if last_mfc1_value < threshold <= current_mfc1_value:
                            threshold_triggered = True
                            threshold_time = total_downsampled / downsample_rate
                            self.main.status.showMessage(
                                f"阈值触发！MFC1: {current_mfc1_value:.3f} SCCM 在 {threshold_time:.3f}s",
                                5000
                            )

                        last_mfc1_value = current_mfc1_value

                    # 精确速率控制
                    target_elapsed = total_downsampled / downsample_rate
                    current_elapsed = time.time() - start_time
                    sleep_time = target_elapsed - current_elapsed

                    if sleep_time > 0.01:  # 至少10ms的睡眠
                        time.sleep(sleep_time)
                else:
                    # 数据不足，等待10ms后重试
                    time.sleep(0.01)

            # 检查是否被提前停止
            if not self._running:
                self.progress.emit(self.node_uid, 0.0)
                self.finished.emit(self.node_uid, "")
                return

            print(f"[RecordingWorker] 数据采集完成: {total_downsampled}/{target_total_points} 点")

            # 数据对齐处理
            sample_counts = [len(samples.get(ch, [])) for ch in sorted(samples.keys())]
            sample_count = min(sample_counts) if len(sample_counts) > 0 else 0

            if sample_count == 0:
                self.progress.emit(self.node_uid, 0.0)
                self.finished.emit(self.node_uid, "")
                return

            # 确保数据长度一致
            aligned_samples = {}
            for ch in sorted(samples.keys()):
                arr = samples[ch]
                if len(arr) < sample_count:
                    pad_val = arr[-1] if len(arr) > 0 else 0.0
                    aligned_samples[ch] = arr + [pad_val] * (sample_count - len(arr))
                else:
                    aligned_samples[ch] = arr[:sample_count]

            # 时间轴基于实际记录的数据点数计算
            times = np.arange(sample_count) / downsample_rate
            df = pd.DataFrame({'Time_s': times})

            # 添加DAQ数据
            for ch in sorted(aligned_samples.keys()):
                df[f"CH{ch}"] = np.array(aligned_samples[ch])

            # 添加上游MFC设定值作为列
            upstream = self.main.canvas.get_connected_sources(self.node_ref)
            for src in upstream:
                if src.node_type == 'mfc':
                    colname = f"SET_{src.title.replace(' ','_')}_SCCM"
                    df[colname] = float(src.setpoint)

            # 保存CSV文件
            os.makedirs("record", exist_ok=True)
            base = getattr(self.node_ref, 'filename', 'record') or 'record'
            startstr = datetime.now().strftime("%Y%m%d_%H%M%S")
            fname = os.path.join("record", f"{base}_{startstr}.csv")

            # 添加注释到CSV的头部
            with open(fname, 'w', newline='', encoding='utf-8') as f:
                f.write(f"# DAQ Recording - Direct Acquisition Mode (方案1)\n")
                f.write(f"# Hardware Sample Rate: 10kHz (固定)\n")
                f.write(f"# Downsample Rate (Record Rate): {downsample_rate} Hz\n")
                f.write(f"# Downsample Method: Segment Average\n")
                f.write(f"# Data Acquisition: Direct from Hardware (参考官方DEMO)\n")
                f.write(f"# Architecture: Simplified Single-Thread Direct Recording\n")
                f.write(f"# \n")
                f.write(f"# Time Column Explanation (时间轴说明):\n")
                f.write(f"# - 时间轴基于实际记录数据点计算: Time_s = 数据点序号 / {downsample_rate} Hz\n")
                f.write(f"# - 时间精度: ±{1.0/downsample_rate:.6f}s\n")
                f.write(f"# \n")
                f.write(f"# MFC1 Threshold: {threshold:.3f} SCCM\n")
                if threshold_triggered and threshold_time is not None:
                    f.write(f"# Threshold Triggered at: {threshold_time:.6f} s\n")
                else:
                    f.write(f"# Threshold NOT Triggered\n")
                f.write(f"# \n")
                f.write(f"# Expected Duration: {dur:.1f} s\n")
                f.write(f"# Actual Duration: {sample_count/downsample_rate:.3f} s\n")
                f.write(f"# Expected Points: {int(dur * downsample_rate)}\n")
                f.write(f"# Actual Points: {sample_count}\n")
                f.write(f"#\n")
                df.to_csv(f, index=False)

            self.progress.emit(self.node_uid, 1.0)
            self.finished.emit(self.node_uid, fname)

        except Exception as e:
            print(f"[RecordingWorker] Error: {e}")
            self.progress.emit(self.node_uid, 0.0)
            self.finished.emit(self.node_uid, "")

    def stop(self):
        self._running = False
        self.wait(2000)

class ExecutionThread(QThread):
    progressed = pyqtSignal(str)
    node_progress = pyqtSignal(str, float)
    current_node = pyqtSignal(str)
    finished_sig = pyqtSignal(bool, str)
    round_changed = pyqtSignal(int, int)  # 当前轮次, 总轮次

    def __init__(self, ordered_nodes, main_ref, repeat_count=1, interval_secs=0.0):
        super().__init__()
        self.ordered_nodes = ordered_nodes
        self.main = main_ref
        self._running = True
        self.repeat_count = repeat_count
        self.interval_secs = interval_secs

    def run(self):
        # 新架构：LightweightDAQThread常驻运行，为UI和RecordingWorker提供统一数据源
        # RecordingWorker从共享缓冲区读取数据，不会与DAQ硬件访问冲突

        try:
            # 多次执行循环
            for round_idx in range(self.repeat_count):
                if not self._running:
                    break

                # 发送当前轮次信号
                self.round_changed.emit(round_idx + 1, self.repeat_count)

                # 执行所有节点
                for node in self.ordered_nodes:
                    if not self._running:
                        break

                    self.current_node.emit(node.uid)
                    self.progressed.emit(f"[Round {round_idx+1}/{self.repeat_count}] Executing {node.title}")

                    if node.node_type == 'mfc':
                        done = threading.Event()
                        result = {'succ': False}

                        def cb(succ, resp):
                            result['succ'] = bool(succ)
                            done.set()

                        cmd = MFCCommand.set_flow(node.address, float(node.setpoint))
                        if self.main.mfc_worker:
                            with self.main.mfc_worker.queue_lock:
                                self.main.mfc_worker.command_queue.append({'cmd': cmd, 'callback': cb})
                            waited = done.wait(2.0)
                            self.node_progress.emit(node.uid, 1.0 if waited and result['succ'] else 0.0)
                        else:
                            self.node_progress.emit(node.uid, 1.0)
                        time.sleep(0.1)
                        continue

                    if node.node_type == 'daq_rec':
                        # FIX: 获取节点的采样率设置（如果有）
                        sample_rate = getattr(node, 'sample_rate', 100.0)

                        # FIX: 使用Event等待recorder真正开始
                        recorder_started = threading.Event()

                        def on_started(uid):
                            if uid == node.uid:
                                recorder_started.set()

                        rw = RecordingWorker(node.uid, node, self.main, sample_rate=sample_rate)
                        rw.progress.connect(self.main.on_node_progress)
                        rw.finished.connect(self.main.recording_finished)
                        rw.started.connect(on_started)  # FIX: 连接started信号

                        self.main.active_recorders[node.uid] = rw
                        rw.start()

                        # FIX: 等待recorder真正开始记录（最多1秒）
                        recorder_started.wait(timeout=1.0)
                        continue

                    if node.node_type == 'wait':
                        dur = getattr(node, 'duration', 1.0)
                        steps = max(10, int(dur*10))

                        # FIX: 使用精确时间控制，避免累积误差
                        start_time = time.time()

                        for i in range(steps):
                            if not self._running:
                                break
                            frac = (i+1)/steps
                            self.node_progress.emit(node.uid, frac)

                            # FIX: 精确时间控制 - 计算应该到达的时间点
                            target_time = start_time + (i + 1) * dur / steps
                            sleep_time = target_time - time.time()

                            if sleep_time > 0:
                                time.sleep(sleep_time)

                        self.node_progress.emit(node.uid, 1.0)
                        continue

                # FIX: 等待所有recorder完成，但可以快速响应停止信号
                # 使用短超时的循环，检查_running状态
                while self.main.active_recorders and self._running:
                    time.sleep(0.1)

                # FIX: 轮次间隔等待，使用短睡眠循环，可快速响应停止信号
                if round_idx < self.repeat_count - 1 and self.interval_secs > 0 and self._running:
                    self.progressed.emit(f"Waiting {self.interval_secs}s before next round...")
                    # 分段睡眠，每次睡0.1秒，可快速响应停止
                    elapsed = 0.0
                    while elapsed < self.interval_secs and self._running:
                        sleep_duration = min(0.1, self.interval_secs - elapsed)
                        time.sleep(sleep_duration)
                        elapsed += sleep_duration

            self.finished_sig.emit(True, "All execution rounds finished")
        except Exception as e:
            self.finished_sig.emit(False, f"Execution error: {e}")
        finally:
            # 新架构：LightweightDAQThread常驻运行，不需要特殊恢复处理
            pass

    def stop(self):
        self._running = False
        # FIX: 使用带超时的wait，避免在多次执行模式下卡死
        # 如果线程在2秒内没有结束，不再等待，避免阻塞主线程
        self.wait(2000)  # 最多等待2秒

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MFC-DAQ 模块化控制系统 v2.0")
        # FIX: 增加窗口默认大小，适应更多内容
        self.resize(1700, 1000)  # 从1500x900增加到1700x1000
        # 设置最小窗口大小，防止内容被压缩
        self.setMinimumSize(1400, 800)
        # 方案1改进：轻量级常驻DAQ线程 - 统一数据源
        self.daq_handle = None; self.daq_thread = None; self.daq_channels = 4
        self.mfc_worker = None; self.serial_port = None; self.scale_default = 1.0
        self.daq_inst = {i:0.0 for i in range(self.daq_channels)}
        self.daq_inst_lock = threading.Lock()  # 数据访问锁
        self.mfc_data = {0: 0.0, 1: 0.0}  # 存储MFC实时流量值 (0=MFC1, 1=MFC2)
        self.mfc_data_lock = threading.Lock()  # MFC数据访问锁

        self.node_map = {}; self.active_recorders = {}; self.exec_thread = None
        self.current_executing_uid = None
        self.is_multi_exec_mode = False  # 是否为多次执行模式
        self.set_dark_theme()  # 优化主题
        self.init_ui()

    def set_dark_theme(self):
        """设置现代化深色主题"""
        palette = QPalette()
        # 主色调
        dark_bg = QColor(30, 33, 38)
        darker_bg = QColor(23, 26, 30)
        mid_bg = QColor(45, 49, 57)
        light_bg = QColor(60, 64, 72)
        accent = QColor(0, 122, 255)
        text = QColor(220, 220, 220)

        palette.setColor(QPalette.Window, dark_bg)
        palette.setColor(QPalette.WindowText, text)
        palette.setColor(QPalette.Base, darker_bg)
        palette.setColor(QPalette.AlternateBase, mid_bg)
        palette.setColor(QPalette.ToolTipBase, light_bg)
        palette.setColor(QPalette.ToolTipText, text)
        palette.setColor(QPalette.Text, text)
        palette.setColor(QPalette.Button, mid_bg)
        palette.setColor(QPalette.ButtonText, text)
        palette.setColor(QPalette.BrightText, Qt.white)
        palette.setColor(QPalette.Highlight, accent)
        palette.setColor(QPalette.HighlightedText, Qt.white)

        QApplication.setPalette(palette)

        # 设置样式表
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1E2126;
            }
            QGroupBox {
                border: 2px solid #3A3F4B;
                border-radius: 8px;
                margin-top: 12px;
                padding: 15px;
                font-weight: bold;
                color: #DCDCDC;
                background-color: #2D3139;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 8px;
                background-color: #2D3139;
            }
            QPushButton {
                background-color: #3A3F4B;
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 10px 20px;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #4A4F5B;
            }
            QPushButton:pressed {
                background-color: #2A2F3B;
            }
            QPushButton:disabled {
                background-color: #2A2F3B;
                color: #666666;
            }
            QComboBox, QSpinBox, QDoubleSpinBox {
                background-color: #1E2126;
                color: #DCDCDC;
                border: 1px solid #3A3F4B;
                border-radius: 4px;
                padding: 6px;
                min-height: 24px;
            }
            QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {
                border: 1px solid #007AFF;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
            QLabel {
                color: #DCDCDC;
                font-size: 11px;
            }
            QStatusBar {
                background-color: #23262E;
                color: #DCDCDC;
                border-top: 1px solid #3A3F4B;
            }
            QToolBar {
                background-color: #2D3139;
                border-bottom: 1px solid #3A3F4B;
                spacing: 5px;
                padding: 5px;
            }
            QToolBar QToolButton {
                background-color: #3A3F4B;
                color: #FFFFFF;
                border-radius: 4px;
                padding: 8px 15px;
                margin: 2px;
            }
            QToolBar QToolButton:hover {
                background-color: #4A4F5B;
            }
        """)
    def init_ui(self):
        cw = QWidget(); self.setCentralWidget(cw); main_layout = QHBoxLayout(cw)

        # FIX: 为左侧控制栏创建可滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)  # 禁用横向滚动
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)  # 按需显示纵向滚动条
        scroll_area.setMinimumWidth(320)  # 设置滚动区域最小宽度
        scroll_area.setMaximumWidth(400)  # 设置滚动区域最大宽度

        left_widget = QWidget()
        left_col = QVBoxLayout(left_widget)
        left_col.setContentsMargins(5, 5, 5, 5)  # 设置边距
        left_col.setSpacing(10)  # 设置控件间距
        # toolbar
        toolbar = QToolBar("Tools"); self.addToolBar(toolbar)
        act_stop_exec = QAction("Stop Execution", self); act_stop_exec.triggered.connect(self.stop_execution)
        act_stop_all = QAction("Stop All Recorders", self); act_stop_all.triggered.connect(self.stop_all_recorders)
        act_delete_sel = QAction("Delete Selected", self); act_delete_sel.triggered.connect(self.delete_selected)
        act_clone_sel = QAction("Clone Selected", self); act_clone_sel.triggered.connect(self.clone_selected)
        act_clear = QAction("Clear Canvas", self); act_clear.triggered.connect(self.clear_canvas)
        toolbar.addAction(act_stop_exec); toolbar.addAction(act_stop_all); toolbar.addSeparator()
        toolbar.addAction(act_delete_sel); toolbar.addAction(act_clone_sel); toolbar.addSeparator()
        toolbar.addAction(act_clear)
        # DAQ group
        g_daq = QGroupBox("DAQ 控制 (常驻)"); gl = QGridLayout()
        # FIX: 设置列伸展，确保标签和控件都有足够空间
        gl.setColumnStretch(1, 1)  # 第二列可伸展

        self.btn_daq_conn = QPushButton("Connect DAQ"); self.btn_daq_conn.clicked.connect(self.on_daq_connect)
        self.cmb_vr = QComboBox(); self.cmb_vr.addItem("±5V",6); self.cmb_vr.addItem("±10V",7)
        # FIX: 固定使用10kHz采样率，添加降采样频率选择
        self.lbl_hardware_sr = QLabel("10kHz (固定)")  # 硬件采样率固定
        self.lbl_hardware_sr.setMinimumWidth(100)  # 设置最小宽度
        self.cmb_downsample_rate = QComboBox()  # 降采样频率
        self.cmb_downsample_rate.setMinimumWidth(100)  # 设置最小宽度
        for v in (10, 100, 500, 1000):
            self.cmb_downsample_rate.addItem(f"{v}Hz", v)
        self.cmb_downsample_rate.setCurrentIndex(self.cmb_downsample_rate.findData(100))  # 默认100Hz
        self.cmb_vr.currentIndexChanged.connect(self.on_voltage_range_changed)
        self.spin_scale = QDoubleSpinBox(); self.spin_scale.setRange(0.1,1e9); self.spin_scale.setValue(self.scale_default)
        self.spin_scale.setMinimumWidth(100)

        # FIX: 为标签设置最小宽度，确保文字显示完整
        lbl_voltage = QLabel("电压范围"); lbl_voltage.setMinimumWidth(80)
        lbl_hw_sr = QLabel("硬件采样"); lbl_hw_sr.setMinimumWidth(80)
        lbl_rec_rate = QLabel("记录频率"); lbl_rec_rate.setMinimumWidth(80)
        lbl_scale = QLabel("缩放比例"); lbl_scale.setMinimumWidth(80)

        gl.addWidget(self.btn_daq_conn,0,0,1,2)
        gl.addWidget(lbl_voltage,1,0); gl.addWidget(self.cmb_vr,1,1)
        gl.addWidget(lbl_hw_sr,2,0); gl.addWidget(self.lbl_hardware_sr,2,1)
        gl.addWidget(lbl_rec_rate,3,0); gl.addWidget(self.cmb_downsample_rate,3,1)
        gl.addWidget(lbl_scale,4,0); gl.addWidget(self.spin_scale,4,1)
        g_daq.setLayout(gl); left_col.addWidget(g_daq)
        # MFC group
        g_mfc = QGroupBox("MFC 串口 (常驻)"); gm = QGridLayout()
        # FIX: 设置列伸展
        gm.setColumnStretch(1, 1)

        self.port_combo = QComboBox(); self.port_combo.setMinimumWidth(150)
        self.refresh_ports_btn = QPushButton("刷新串口"); self.refresh_ports_btn.clicked.connect(self.refresh_ports)
        self.baud_combo = QComboBox(); self.baud_combo.addItems(['9600','19200','38400','115200'])
        self.baud_combo.setCurrentText('9600'); self.baud_combo.setMinimumWidth(100)
        self.btn_serial_conn = QPushButton("Connect MFC"); self.btn_serial_conn.clicked.connect(self.on_serial_toggle)

        # FIX: 为标签设置最小宽度
        lbl_port = QLabel("串口"); lbl_port.setMinimumWidth(60)
        lbl_baud = QLabel("波特率"); lbl_baud.setMinimumWidth(60)

        gm.addWidget(lbl_port,0,0); gm.addWidget(self.port_combo,0,1)
        gm.addWidget(self.refresh_ports_btn,1,0,1,2)
        gm.addWidget(lbl_baud,2,0); gm.addWidget(self.baud_combo,2,1)
        gm.addWidget(self.btn_serial_conn,3,0,1,2)
        g_mfc.setLayout(gm); left_col.addWidget(g_mfc)
        # palette
        pal = QGroupBox("模块面板 — 点击添加模块"); pal_layout = QHBoxLayout()
        btn_add_mfc = QPushButton("Add MFC Set"); btn_add_mfc.clicked.connect(self.add_mfc_node)
        btn_add_daq = QPushButton("Add DAQ Recorder"); btn_add_daq.clicked.connect(self.add_daq_node)
        btn_add_wait = QPushButton("Add Wait"); btn_add_wait.clicked.connect(self.add_wait_node)
        pal_layout.addWidget(btn_add_mfc); pal_layout.addWidget(btn_add_daq); pal_layout.addWidget(btn_add_wait); pal.setLayout(pal_layout)
        left_col.addWidget(pal)
        # execute
        exec_box = QGroupBox("执行"); exl = QVBoxLayout()
        self.btn_exec_graph = QPushButton("Execute Graph")
        self.btn_exec_graph.clicked.connect(self.on_execute_graph)
        self.btn_multi_exec = QPushButton("Multi Execute")
        self.btn_multi_exec.clicked.connect(self.on_multi_execute)

        # 紧急停止按钮 - 使用红色醒目样式
        self.btn_emergency_stop = QPushButton("⚠ 紧急停止 (MFC1→0)")
        self.btn_emergency_stop.clicked.connect(self.emergency_stop)
        self.btn_emergency_stop.setStyleSheet("""
            QPushButton {
                background-color: #DC3545;
                color: #FFFFFF;
                border: 2px solid #C82333;
                border-radius: 6px;
                padding: 12px 20px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #C82333;
                border: 2px solid #BD2130;
            }
            QPushButton:pressed {
                background-color: #BD2130;
            }
        """)

        self.lbl_round_info = QLabel("执行轮次: --")
        self.lbl_round_info.setStyleSheet("""
            QLabel {
                background-color: #1E2126;
                border: 1px solid #007AFF;
                border-radius: 4px;
                padding: 8px;
                color: #00D9FF;
                font-weight: bold;
            }
        """)
        self.lbl_round_info.setAlignment(Qt.AlignCenter)
        exl.addWidget(self.btn_exec_graph)
        exl.addWidget(self.btn_multi_exec)
        exl.addWidget(self.btn_emergency_stop)
        exl.addWidget(self.lbl_round_info)
        exec_box.setLayout(exl); left_col.addWidget(exec_box)
        # instants
        g_inst = QGroupBox("📊 实时数据监控"); gi = QGridLayout()
        gi.setSpacing(10)

        # DAQ数据显示 - 使用卡片式设计
        self.lbl_daq=[]
        for i in range(4):
            lbl = QLabel("0.000000")
            lbl.setFont(QFont("Consolas", 10, QFont.Bold))
            lbl.setStyleSheet("""
                QLabel {
                    background-color: #1E2126;
                    border: 1px solid #007AFF;
                    border-radius: 4px;
                    padding: 6px;
                    color: #00D9FF;
                    min-width: 100px;
                }
            """)
            lbl.setAlignment(Qt.AlignCenter)

            ch_label = QLabel(f"CH{i}")
            ch_label.setStyleSheet("color: #007AFF; font-weight: bold; min-width: 40px;")
            ch_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

            gi.addWidget(ch_label, i, 0)
            gi.addWidget(lbl, i, 1)
            self.lbl_daq.append(lbl)

        # MFC数据显示
        self.lbl_mfc1 = QLabel("0.000")
        self.lbl_mfc1.setFont(QFont("Consolas", 10, QFont.Bold))
        self.lbl_mfc1.setStyleSheet("""
            QLabel {
                background-color: #1E2126;
                border: 1px solid #FF9500;
                border-radius: 4px;
                padding: 6px;
                color: #FFA500;
                min-width: 100px;
            }
        """)
        self.lbl_mfc1.setAlignment(Qt.AlignCenter)

        self.lbl_mfc2 = QLabel("0.000")
        self.lbl_mfc2.setFont(QFont("Consolas", 10, QFont.Bold))
        self.lbl_mfc2.setStyleSheet("""
            QLabel {
                background-color: #1E2126;
                border: 1px solid #FF3B30;
                border-radius: 4px;
                padding: 6px;
                color: #FF6B60;
                min-width: 100px;
            }
        """)
        self.lbl_mfc2.setAlignment(Qt.AlignCenter)

        mfc1_label = QLabel("MFC1")
        mfc1_label.setStyleSheet("color: #FFA500; font-weight: bold; min-width: 40px;")
        mfc1_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        mfc2_label = QLabel("MFC2")
        mfc2_label.setStyleSheet("color: #FF6B60; font-weight: bold; min-width: 40px;")
        mfc2_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        gi.addWidget(mfc1_label, 4, 0)
        gi.addWidget(self.lbl_mfc1, 4, 1)
        gi.addWidget(mfc2_label, 5, 0)
        gi.addWidget(self.lbl_mfc2, 5, 1)
        gi.setColumnStretch(1, 1)  # 让第二列（数值列）可以伸展
        g_inst.setLayout(gi); left_col.addWidget(g_inst); left_col.addStretch()

        # FIX: 将left_widget设置到滚动区域
        scroll_area.setWidget(left_widget)
        main_layout.addWidget(scroll_area)
        # canvas
        self.canvas = CanvasView(self); main_layout.addWidget(self.canvas, 1)
        self.status = QStatusBar(); self.setStatusBar(self.status)
        self.refresh_ports()
    # helpers
    def register_node(self, node):
        self.node_map[node.uid] = node
    def delete_node(self, node):
        try:
            if node.uid in self.active_recorders:
                rw = self.active_recorders[node.uid]; rw.stop(); del self.active_recorders[node.uid]
        except: pass
        self.canvas.remove_connections_for_node(node)
        try: self.canvas.scene.removeItem(node)
        except: pass
        try: self.canvas.nodes.remove(node)
        except: pass
        try: del self.node_map[node.uid]
        except: pass
        self.canvas.scene.update(); self.status.showMessage(f"Deleted {node.title}",2000)
    def clone_node(self, node):
        new = NodeItem(node.title, node.node_type, self.canvas.scene, {'main': self})
        if node.node_type == 'mfc':
            new.setpoint = node.setpoint
            new.address = node.address
        elif node.node_type == 'daq_rec':
            new.duration = node.duration
            new.filename = node.filename + "_copy"
            new.sample_rate = getattr(node, 'sample_rate', 100.0)  # FIX: 克隆采样率
            new.threshold = getattr(node, 'threshold', 0.0)  # 克隆阈值
        elif node.node_type == 'wait':
            new.duration = node.duration
        pos = node.pos() + QPointF(30, 30)
        self.canvas.add_node(new, pos)
        self.status.showMessage(f"Cloned {node.title}", 2000)
    # delete/clone selected
    def delete_selected(self):
        items = self.canvas.scene.selectedItems()
        nodes = [it for it in items if isinstance(it, NodeItem)]
        for n in nodes: self.delete_node(n)
    def clone_selected(self):
        items = self.canvas.scene.selectedItems()
        nodes = [it for it in items if isinstance(it, NodeItem)]
        for n in nodes: self.clone_node(n)
    def clear_canvas(self):
        # stop exec and recorders
        self.stop_execution(); self.stop_all_recorders()
        self.canvas.clear_all(); self.node_map.clear(); self.active_recorders.clear(); self.status.showMessage("Canvas cleared",2000)
    # DAQ
    def on_voltage_range_changed(self):
        """电压范围修改时的回调"""
        if self.daq_thread:  # 如果DAQ已连接
            self.status.showMessage("⚠ 电压范围已修改，请断开并重新连接DAQ使其生效", 5000)

    def on_daq_connect(self):
        if self.daq_thread:
            self.stop_daq(); self.btn_daq_conn.setText("Connect DAQ"); self.status.showMessage("DAQ disconnected",2000); return

        if not lib:
            QMessageBox.warning(self, "Warning", "DAQ DLL not found — demo mode.")
            # Demo模式：创建轻量级线程但handle为None
            self.daq_thread = LightweightDAQThread(
                None,
                list(range(self.daq_channels)),
                scale_fn=lambda: float(self.spin_scale.value())
            )
            self.daq_thread.instant_ready.connect(self.on_daq_inst)
            self.daq_thread.start()
            self.btn_daq_conn.setText("Disconnect DAQ")
            self.status.showMessage("DAQ running in Demo Mode (轻量级常驻线程)",2000)
            return

        # 方案1改进：创建轻量级常驻DAQ线程 - 统一数据源
        try:
            raw = lib.DAQ122_New()
            if not raw:
                QMessageBox.critical(self,"Error","DAQ handle fail"); return
            h = ctypes.c_void_p(raw)

            if not lib.DAQ122_InitializeDevice(h) or not lib.DAQ122_ConnectedDevice(h):
                lib.DAQ122_Delete(h); raise RuntimeError("Init/Connect failed")

            vr = self.cmb_vr.currentData()
            # 固定使用10kHz采样率
            sr = 10000  # 10kHz
            lib.DAQ122_ConfigureSamplingParameters(h, ctypes.c_uint32(vr), ctypes.c_uint32(sr))
            lib.DAQ122_ConfigADCChannel(h, ctypes.c_uint32((1<<self.daq_channels)-1))
            lib.DAQ122_StartCollection(h)

            self.daq_handle = h

            # 启动轻量级常驻DAQ线程
            self.daq_thread = LightweightDAQThread(
                self.daq_handle,
                list(range(self.daq_channels)),
                scale_fn=lambda: float(self.spin_scale.value())
            )
            self.daq_thread.instant_ready.connect(self.on_daq_inst)
            self.daq_thread.start()

            self.btn_daq_conn.setText("Disconnect DAQ")
            self.status.showMessage("DAQ connected - Lightweight Thread Mode (统一数据源)",2000)

        except Exception as e:
            QMessageBox.critical(self,"Error",str(e))
            self.daq_handle = None
            self.daq_thread = None
    def stop_daq(self):
        # 停止轻量级常驻DAQ线程
        if self.daq_thread:
            self.daq_thread.stop()
            self.daq_thread = None

        # 停止DAQ设备
        if self.daq_handle and lib:
            try:
                lib.DAQ122_StopCollection(self.daq_handle)
                lib.DAQ122_Delete(self.daq_handle)
            except: pass
            self.daq_handle = None

        self.btn_daq_conn.setText("Connect DAQ")
        self.status.showMessage("DAQ disconnected",2000)

    def on_daq_inst(self, data_dict, ds_sr):
        """接收轻量级DAQ线程的实时数据并更新UI显示"""
        with self.daq_inst_lock:
            for ch, val in data_dict.items():
                self.daq_inst[ch] = val
                if 0 <= ch < len(self.lbl_daq):
                    self.lbl_daq[ch].setText(f"{val:.6f}")

    # MFC
    def refresh_ports(self):
        self.port_combo.clear()
        if serial:
            try:
                ports = serial.tools.list_ports.comports()
                for p in ports: self.port_combo.addItem(f"{p.device} - {p.description}")
            except: self.port_combo.addItem("COM1 (error listing)")
        else:
            self.port_combo.addItem("COM1 (pyserial missing)")
    def on_serial_toggle(self):
        if self.mfc_worker:
            self.disconnect_mfc(); self.btn_serial_conn.setText("Connect MFC"); self.status.showMessage("MFC disconnected",2000); return
        txt = self.port_combo.currentText()
        if not txt: QMessageBox.warning(self,"警告","请选择串口"); return
        port = txt.split(' - ')[0]; baud = int(self.baud_combo.currentText()) if hasattr(self,'baud_combo') else 9600
        try:
            if serial: ser = serial.Serial(port=port, baudrate=baud, timeout=0.1)
            else:
                ser = None; QMessageBox.warning(self,"Warning","pyserial 未安装，MFC 将以模拟模式运行。")
        except Exception as e:
            QMessageBox.critical(self,"Error",f"打开串口失败: {e}"); return
        self.mfc_worker = SerialWorker(); self.mfc_worker.set_serial_port(ser); self.mfc_worker.data_received.connect(self.on_mfc_data); self.mfc_worker.error_occurred.connect(lambda msg: self.status.showMessage(msg,3000)); self.mfc_worker.start()
        self.serial_port = ser; self.btn_serial_conn.setText("Disconnect MFC"); self.status.showMessage("MFC connected",2000)
    def disconnect_mfc(self):
        if self.mfc_worker: self.mfc_worker.stop(); self.mfc_worker = None
        if self.serial_port:
            try: self.serial_port.close()
            except: pass
            self.serial_port = None
    def on_mfc_data(self, channel, value):
        # 更新显示
        if channel == 0: self.lbl_mfc1.setText(f"{value:.3f}")
        else: self.lbl_mfc2.setText(f"{value:.3f}")
        # 存储实时数据供RecordingWorker使用
        with self.mfc_data_lock:
            self.mfc_data[channel] = value
    # nodes
    def add_mfc_node(self):
        node = NodeItem("MFC Set",'mfc', self.canvas.scene, {'main': self}); node.setpoint=0.0; node.address=1; self.canvas.add_node(node)
    def add_daq_node(self):
        node = NodeItem("DAQ Recorder", 'daq_rec', self.canvas.scene, {'main': self})
        node.duration = 5.0
        node.filename = "record"
        node.sample_rate = 100.0  # FIX: 添加默认采样率
        node.threshold = 0.0  # 添加默认阈值
        self.canvas.add_node(node)
    def add_wait_node(self):
        node = NodeItem("Wait",'wait', self.canvas.scene, {'main': self}); node.duration=1.0; self.canvas.add_node(node)
    def edit_node(self, node):
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Edit: {node.title}")
        layout = QFormLayout(dlg)

        if node.node_type == 'mfc':
            addr_spin = QSpinBox()
            addr_spin.setRange(1, 31)
            addr_spin.setValue(node.address)

            sp = QDoubleSpinBox()
            sp.setRange(0, 10000)
            sp.setDecimals(3)
            sp.setValue(node.setpoint)

            layout.addRow(QLabel("Address:"), addr_spin)
            layout.addRow(QLabel("Setpoint (SCCM):"), sp)

        elif node.node_type == 'daq_rec':
            dur_spin = QDoubleSpinBox()
            dur_spin.setRange(0.1, 36000)
            dur_spin.setDecimals(2)
            dur_spin.setValue(node.duration)

            fname_edit = QLineEdit()
            fname_edit.setText(node.filename if getattr(node, 'filename', None) else "")

            # FIX: 添加采样率设置
            sample_rate_spin = QDoubleSpinBox()
            sample_rate_spin.setRange(1.0, 1000.0)
            sample_rate_spin.setDecimals(1)
            sample_rate_spin.setValue(getattr(node, 'sample_rate', 100.0))
            sample_rate_spin.setSuffix(" Hz")

            # 添加阈值设置
            threshold_spin = QDoubleSpinBox()
            threshold_spin.setRange(0.0, 10000.0)
            threshold_spin.setDecimals(3)
            threshold_spin.setValue(getattr(node, 'threshold', 0.0))
            threshold_spin.setSuffix(" SCCM")

            layout.addRow(QLabel("Duration (s):"), dur_spin)
            layout.addRow(QLabel("Sample Rate:"), sample_rate_spin)
            layout.addRow(QLabel("MFC1 Threshold:"), threshold_spin)
            layout.addRow(QLabel("Filename (base):"), fname_edit)

        else:
            dur_spin = QDoubleSpinBox()
            dur_spin.setRange(0.1, 36000)
            dur_spin.setDecimals(2)
            dur_spin.setValue(node.duration)

            layout.addRow(QLabel("Wait (s):"), dur_spin)

        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(dlg.accept)
        btn_box.rejected.connect(dlg.reject)
        layout.addRow(btn_box)

        res = dlg.exec_()

        if res == QDialog.Accepted:
            if node.node_type == 'mfc':
                node.address = addr_spin.value()
                node.setpoint = float(sp.value())
            elif node.node_type == 'daq_rec':
                node.duration = float(dur_spin.value())
                node.sample_rate = float(sample_rate_spin.value())  # FIX: 保存采样率
                node.threshold = float(threshold_spin.value())  # 保存阈值
                node.filename = fname_edit.text().strip() or "record"
            else:
                node.duration = float(dur_spin.value())

            node.update()
            self.canvas.scene.update()
    # recording finished
    def recording_finished(self, uid, fname):
        node = self.node_map.get(uid)
        if node: node.set_progress(1.0); node.is_executing = False; node.update()
        if fname:
            # 多次执行模式下不弹出对话框
            if not self.is_multi_exec_mode:
                QMessageBox.information(self, "Recording finished", f"Recorder '{node.title}' finished and saved:\n{fname}")
            self.status.showMessage(f"Recorder {node.title} saved to {fname}", 5000)
        else:
            if not self.is_multi_exec_mode:
                QMessageBox.warning(self,"Recording", f"Recorder '{node.title}' stopped without saving.")
        try: del self.active_recorders[uid]
        except: pass
    def on_node_progress(self, uid, frac):
        node = self.node_map.get(uid)
        if node: node.set_progress(frac)
    # execute
    def _get_execution_order(self):
        """获取执行顺序（拓扑排序）"""
        adj, indeg = self.canvas.get_graph_edges()
        q = [n for n,d in indeg.items() if d==0]; ordered=[]
        while q:
            n = q.pop(0); ordered.append(n)
            for m in adj.get(n, []):
                indeg[m]-=1
                if indeg[m]==0: q.append(m)
        if len(ordered) != len(self.canvas.nodes):
            involved = set()
            for p1,p2 in self.canvas.connections: involved.add(p1.owner); involved.add(p2.owner)
            sub_nodes = list(involved); sub_adj={n:[] for n in sub_nodes}; sub_indeg={n:0 for n in sub_nodes}
            for p1,p2 in self.canvas.connections:
                if p1.owner in sub_nodes and p2.owner in sub_nodes:
                    sub_adj[p1.owner].append(p2.owner); sub_indeg[p2.owner]+=1
            q2=[n for n,d in sub_indeg.items() if d==0]; ord2=[]
            while q2:
                a=q2.pop(0); ord2.append(a)
                for b in sub_adj.get(a, []):
                    sub_indeg[b]-=1
                    if sub_indeg[b]==0: q2.append(b)
            if len(ord2) != len(sub_nodes):
                return None
            ordered = ord2 + [n for n in self.canvas.nodes if n not in sub_nodes]

        # FIX: 去除执行顺序中的重复节点，避免一个daq_recorder被执行多次
        seen_uids = set()
        unique_ordered = []
        for node in ordered:
            if node.uid not in seen_uids:
                unique_ordered.append(node)
                seen_uids.add(node.uid)

        return unique_ordered

    def _start_execution(self, ordered, repeat_count=1, interval_secs=0.0):
        """启动执行线程"""
        names = [n.title for n in ordered]
        self.status.showMessage("Execution order: " + " -> ".join(names), 4000)

        # prepare connection order mapping for canvas (dst index)
        exec_index = {node.uid: i+1 for i, node in enumerate(ordered)}
        exec_order_map = {}
        for p_out, p_in in self.canvas.connections:
            key = (p_out.owner.uid, p_in.owner.uid)
            exec_order_map[key] = exec_index.get(p_in.owner.uid, None)
        self.canvas.exec_order_map = {k:v for k,v in exec_order_map.items() if v is not None}
        self.canvas.scene.update()

        # 设置多次执行模式标志
        self.is_multi_exec_mode = (repeat_count > 1)

        # start execution thread
        self.exec_thread = ExecutionThread(ordered, self, repeat_count, interval_secs)
        self.exec_thread.progressed.connect(lambda s: self.status.showMessage(s, 3000))
        self.exec_thread.node_progress.connect(self.on_node_progress)
        self.exec_thread.current_node.connect(self.on_current_node)
        self.exec_thread.finished_sig.connect(self.on_execution_finished)
        self.exec_thread.round_changed.connect(self.on_round_changed)

        # clear previous executing flags
        for n in self.canvas.nodes:
            n.is_executing = False; n.set_progress(0.0)

        # 更新轮次显示
        if repeat_count > 1:
            self.lbl_round_info.setText(f"执行轮次: 0/{repeat_count}")
        else:
            self.lbl_round_info.setText("执行轮次: 1/1")

        self.exec_thread.start()

    def on_execute_graph(self):
        """单次执行图"""
        ordered = self._get_execution_order()
        if ordered is None:
            QMessageBox.critical(self,"Execution Error","检测到模块连接中存在环路（cycle）。请修正后再执行。")
            return
        self._start_execution(ordered, repeat_count=1, interval_secs=0.0)

    def on_multi_execute(self):
        """多次执行图 - 弹出对话框"""
        ordered = self._get_execution_order()
        if ordered is None:
            QMessageBox.critical(self,"Execution Error","检测到模块连接中存在环路（cycle）。请修正后再执行。")
            return

        # 创建对话框
        dlg = QDialog(self)
        dlg.setWindowTitle("多次执行设置")
        layout = QFormLayout(dlg)

        # 执行次数输入
        repeat_spin = QSpinBox()
        repeat_spin.setRange(1, 10000)
        repeat_spin.setValue(10)
        repeat_spin.setSuffix(" 次")

        # 间隔时间输入
        interval_spin = QDoubleSpinBox()
        interval_spin.setRange(0.0, 3600.0)
        interval_spin.setDecimals(1)
        interval_spin.setValue(5.0)
        interval_spin.setSuffix(" 秒")

        layout.addRow(QLabel("执行次数:"), repeat_spin)
        layout.addRow(QLabel("每次间隔:"), interval_spin)

        btn_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(dlg.accept)
        btn_box.rejected.connect(dlg.reject)
        layout.addRow(btn_box)

        res = dlg.exec_()

        if res == QDialog.Accepted:
            repeat_count = repeat_spin.value()
            interval_secs = interval_spin.value()
            self._start_execution(ordered, repeat_count, interval_secs)

    def on_round_changed(self, current_round, total_rounds):
        """更新轮次显示"""
        self.lbl_round_info.setText(f"执行轮次: {current_round}/{total_rounds}")
        # 重置节点进度条
        for n in self.canvas.nodes:
            n.set_progress(0.0)

    def on_current_node(self, uid):
        # highlight current node
        # clear previous
        if self.current_executing_uid:
            prev = self.node_map.get(self.current_executing_uid)
            if prev: prev.is_executing = False; prev.update()
        node = self.node_map.get(uid)
        if node:
            node.is_executing = True; node.update()
            self.current_executing_uid = uid
    def on_execution_finished(self, ok, msg):
        # clear highlights and exec order map
        for n in self.canvas.nodes:
            n.is_executing = False; n.update()
        self.canvas.exec_order_map = {}
        self.canvas.scene.update()

        # 重置轮次显示
        self.lbl_round_info.setText("执行轮次: --")

        if ok:
            self.status.showMessage(msg, 4000)
            # 多次执行完成后弹出提示框
            if self.is_multi_exec_mode:
                QMessageBox.information(self, "执行完成", "所有轮次执行完成！")
        else:
            QMessageBox.critical(self,"Execution", msg)

        # 重置多次执行模式标志
        self.is_multi_exec_mode = False
        self.exec_thread = None; self.current_executing_uid = None
    # stop execution / recorders
    def stop_execution(self):
        if self.exec_thread:
            self.exec_thread.stop(); self.exec_thread = None
            for n in self.canvas.nodes:
                n.is_executing = False; n.update()
            self.canvas.exec_order_map = {}; self.canvas.scene.update()
            self.status.showMessage("Execution stopped", 2000)
    def stop_all_recorders(self):
        for uid, rw in list(self.active_recorders.items()):
            try: rw.stop()
            except: pass
            try: del self.active_recorders[uid]
            except: pass
        self.status.showMessage("Stopped all recorders", 2000)

    def emergency_stop(self):
        """紧急停止：停止所有执行并将MFC1流量设为0"""
        # FIX: 先停止所有录制器，再停止执行线程，避免死锁
        # 因为ExecutionThread会等待active_recorders清空
        self.stop_all_recorders()

        # 停止执行线程
        self.stop_execution()

        # 将MFC1(地址1,氢气)的流量设置为0
        if self.mfc_worker:
            def set_mfc1_zero_callback(success, resp):
                if success:
                    self.status.showMessage("紧急停止完成：MFC1流量已设为0", 3000)
                else:
                    self.status.showMessage("警告：MFC1流量设置失败", 3000)

            cmd = MFCCommand.set_flow(1, 0.0)  # 地址1为MFC1（氢气）
            with self.mfc_worker.queue_lock:
                self.mfc_worker.command_queue.append({
                    'cmd': cmd,
                    'callback': set_mfc1_zero_callback
                })
        else:
            self.status.showMessage("紧急停止完成（MFC未连接）", 3000)

        # 重置轮次显示
        self.lbl_round_info.setText("执行轮次: --")
        self.is_multi_exec_mode = False

        QMessageBox.warning(self, "紧急停止", "紧急停止已执行！\n所有任务已停止，MFC1流量已设为0。")

    # close
    def closeEvent(self, ev):
        try: self.stop_execution()
        except: pass
        try: self.stop_all_recorders()
        except: pass
        try: self.stop_daq()
        except: pass
        try: self.disconnect_mfc()
        except: pass
        ev.accept()

def main():
    # FIX: 在创建QApplication之前设置DPI感知
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setStyle(QStyleFactory.create("Fusion"))
    win = MainWindow(); win.show()
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()
