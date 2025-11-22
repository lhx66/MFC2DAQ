# 打包文件命令：pyinstaller --onefile --windowed --icon=icon.ico --add-binary "libdaq-2.0.0.dll;." DAQ122_main.py
import sys
import os
import math
import ctypes
import numpy as np
import pandas as pd
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QCheckBox, QLabel, QComboBox, QDoubleSpinBox,
    QSpinBox, QTableWidget, QTableWidgetItem, QGroupBox,
    QStatusBar, QStyleFactory, QStyle, QGridLayout, QProgressBar
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QPalette, QFont, QIcon
import pyqtgraph as pg

# ————————————————— DLL 接口映射 —————————————————
lib = ctypes.WinDLL("./libdaq-2.0.0.dll")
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

class AcquisitionThread(QThread):
    data_ready = pyqtSignal(dict, float)
    def __init__(self, handle, buf_size, sr, channels, dec_fn, scale_fn):
        super().__init__()
        self.handle = handle
        self.buf_size = buf_size
        self.sr = sr
        self.channels = channels
        self.dec_fn = dec_fn
        self.scale_fn = scale_fn
        self._running = True

    def run(self):
        BufType = ctypes.c_double * self.buf_size
        while self._running:
            if not self.handle:
                self.msleep(10)
                continue
            try:
                valid = lib.DAQ122_ADCDataBufferIsValid(self.handle, ctypes.c_uint32(self.buf_size))
                if not valid:
                    self.msleep(10)
                    continue
                latest = {}
                for ch in self.channels:
                    buf = BufType()
                    ok = lib.DAQ122_TryReadData(
                        self.handle,
                        ctypes.c_uint8(ch),
                        buf,
                        ctypes.c_uint32(self.buf_size),
                        ctypes.c_uint32(100)
                    )
                    if not ok:
                        continue
                    arr = np.frombuffer(buf, count=self.buf_size, dtype=np.float64) * self.scale_fn()
                    dec = self.dec_fn()
                    latest[ch] = arr[::dec]
                self.data_ready.emit(latest, self.sr / self.dec_fn())
            except OSError:
                pass
            self.msleep(10)

    def stop(self):
        self._running = False
        self.quit()
        self.wait()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        QApplication.setStyle(QStyleFactory.create("Fusion"))
        self.setDarkPalette()
        pg.setConfigOption('background', '#2D3139')
        pg.setConfigOption('foreground', '#D7D7D7')

        self.channel_count = 4
        self.handle = None
        self.acq_thread = None
        self.record_active = False
        self.raw_curves = []

        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("DAQ122 Data Acquisition System")
        self.setWindowIcon(QIcon(self.style().standardIcon(QStyle.SP_ComputerIcon)))
        self.resize(1200, 920)

        cw = QWidget()
        self.setCentralWidget(cw)
        main_lay = QVBoxLayout(cw)

        # Device Control
        dg = QGroupBox("Device Control")
        dl = QHBoxLayout(dg)
        self.btn_conn = QPushButton("Connect")
        self.btn_disc = QPushButton("Disconnect")
        self.btn_disc.setEnabled(False)
        self.lbl_stat = QLabel("Status: Disconnected")
        self.lbl_stat.setFont(QFont("", 10, QFont.Bold))
        self.btn_conn.clicked.connect(self.on_connect)
        self.btn_disc.clicked.connect(self.on_disconnect)
        dl.addWidget(self.btn_conn)
        dl.addWidget(self.btn_disc)
        dl.addWidget(self.lbl_stat)
        main_lay.addWidget(dg)

        # Real-time Plot
        pg_box = QGroupBox("Real-time Plot")
        pg_l = QVBoxLayout(pg_box)
        self.plot = pg.PlotWidget()
        self.plot.showGrid(x=True, y=True)
        self.plot.addLegend(offset=(10, 10))
        pg_l.addWidget(self.plot)
        main_lay.addWidget(pg_box)

        # Acquisition & Settings & Recording
        ag = QGroupBox("Acquisition & Settings")
        al = QGridLayout(ag)
        # Voltage
        self.cmb_vr = QComboBox()
        self.cmb_vr.addItem("±5V", 6)
        self.cmb_vr.addItem("±10V", 7)
        self.cmb_vr.currentIndexChanged.connect(self.on_set_rate)
        al.addWidget(QLabel("Voltage:"), 0, 0)
        al.addWidget(self.cmb_vr, 0, 1)
        # Sample Rate
        self.cmb_sr = QComboBox()
        for v in (10,100,500,1000,5000,10000,50000,100000,200000):
            label = f"{v}Hz" if v<1000 else f"{v//1000}kHz"
            self.cmb_sr.addItem(label, v)
        self.cmb_sr.setCurrentIndex(self.cmb_sr.findData(200000))
        self.cmb_sr.currentIndexChanged.connect(self.on_set_rate)
        self.cmb_sr.currentIndexChanged.connect(self._on_sr_change)
        al.addWidget(QLabel("Sample Rate:"), 0, 2)
        al.addWidget(self.cmb_sr, 0, 3)
        # Scale
        self.spin_scale = QDoubleSpinBox()
        self.spin_scale.setRange(0.1, 1e5)
        self.spin_scale.setValue(20000)
        al.addWidget(QLabel("Scale:"), 0, 4)
        al.addWidget(self.spin_scale, 0, 5)
        # Decimation
        self.spin_dec = QSpinBox()
        self.spin_dec.setRange(1, 10000)
        self.spin_dec.setValue(max(1, self.cmb_sr.currentData() // 1000))
        al.addWidget(QLabel("Decimation:"), 1, 0)
        al.addWidget(self.spin_dec, 1, 1)
        # Channels
        self.checks = []
        for i in range(self.channel_count):
            cb = QCheckBox(f"CH{i}")
            cb.setChecked(i == 0)
            cb.stateChanged.connect(self._update_visibility)
            self.checks.append(cb)
            al.addWidget(cb, 1, 2 + i)
        # Select/Deselect All
        btn_sel = QPushButton("Select All")
        btn_desel = QPushButton("Deselect All")
        btn_sel.clicked.connect(lambda: [cb.setChecked(True) for cb in self.checks])
        btn_desel.clicked.connect(lambda: [cb.setChecked(False) for cb in self.checks])
        al.addWidget(btn_sel, 1, 2 + self.channel_count)
        al.addWidget(btn_desel, 1, 3 + self.channel_count)
        # Recording controls
        self.spin_dur = QDoubleSpinBox()
        self.spin_dur.setRange(0.1, 200.0)
        self.spin_dur.setValue(5.0)
        self.cmb_fmt = QComboBox()
        self.cmb_fmt.addItems(["csv", "excel"])
        self.btn_rec = QPushButton("Start Record")
        self.btn_rec.clicked.connect(self.start_record)
        al.addWidget(QLabel("Rec Dur(s):"), 2, 0)
        al.addWidget(self.spin_dur, 2, 1)
        al.addWidget(QLabel("Format:"), 2, 2)
        al.addWidget(self.cmb_fmt, 2, 3)
        al.addWidget(self.btn_rec, 2, 4)
        main_lay.addWidget(ag)

        # Statistics Table with Instant
        self.table = QTableWidget(self.channel_count, 4)
        self.table.setHorizontalHeaderLabels(["Min", "Max", "Mean", "Inst"])
        self.table.setVerticalHeaderLabels([f"CH{i}" for i in range(self.channel_count)])
        main_lay.addWidget(self.table)

        # Save Progress Bar
        self.save_progress = QProgressBar()
        self.save_progress.setVisible(False)
        main_lay.addWidget(self.save_progress)

        self.setStatusBar(QStatusBar())

    def _on_sr_change(self):
        self.spin_dec.setValue(max(1, self.cmb_sr.currentData() // 1000))

    def on_set_rate(self):
        if not self.handle:
            return
        vr = self.cmb_vr.currentData()
        sr = self.cmb_sr.currentData()
        if not lib.DAQ122_ConfigureSamplingParameters(
            self.handle, ctypes.c_uint32(vr), ctypes.c_uint32(sr)
        ):
            self.statusBar().showMessage("Failed to reconfigure", 3000)
            return
        lib.DAQ122_ConfigADCChannel(
            self.handle, ctypes.c_uint32((1 << self.channel_count) - 1)
        )
        if self.acq_thread:
            self.acq_thread.stop()
        self.plot.clear()
        self.raw_curves.clear()
        colors = [(255,0,0), (0,255,0), (0,0,255), (255,255,0)]
        for i in range(self.channel_count):
            pen = pg.mkPen(color=colors[i % 4], width=1.5)
            c = self.plot.plot([], [], pen=pen, name=f"CH{i}")
            self.raw_curves.append(c)
        self._update_visibility()
        self.acq_thread = AcquisitionThread(
            handle=self.handle,
            buf_size=sr,
            sr=sr,
            channels=list(range(self.channel_count)),
            dec_fn=self.spin_dec.value,
            scale_fn=lambda: self.spin_scale.value()
        )
        self.acq_thread.data_ready.connect(self.update_plot)
        self.acq_thread.start()
        self.lbl_stat.setText(f"Status: Running @ {sr}Hz, {self.cmb_vr.currentText()}")

    def on_connect(self):
        raw = lib.DAQ122_New()
        if not raw:
            self.statusBar().showMessage("Failed to create handle", 3000)
            return
        h = ctypes.c_void_p(raw)
        try:
            if not lib.DAQ122_InitializeDevice(h) or not lib.DAQ122_ConnectedDevice(h):
                raise RuntimeError("Init/Connect failed")
            vr, sr = self.cmb_vr.currentData(), self.cmb_sr.currentData()
            if not lib.DAQ122_ConfigureSamplingParameters(
                h, ctypes.c_uint32(vr), ctypes.c_uint32(sr)
            ):
                raise RuntimeError("ConfigureSamplingParameters failed")
            lib.DAQ122_ConfigADCChannel(
                h, ctypes.c_uint32((1 << self.channel_count) - 1)
            )
            if not lib.DAQ122_StartCollection(h):
                raise RuntimeError("StartCollection failed")
        except Exception as e:
            self.statusBar().showMessage(str(e), 5000)
            return

        self.handle = h
        self.btn_conn.setEnabled(False)
        self.btn_disc.setEnabled(True)
        self.lbl_stat.setText(f"Status: Running @ {sr}Hz, {self.cmb_vr.currentText()}")

        self.plot.clear()
        self.raw_curves.clear()
        colors = [(255,0,0), (0,255,0), (0,0,255), (255,255,0)]
        for i in range(self.channel_count):
            pen = pg.mkPen(color=colors[i % 4], width=1.5)
            c = self.plot.plot([], [], pen=pen, name=f"CH{i}")
            self.raw_curves.append(c)
        self._update_visibility()

        self.acq_thread = AcquisitionThread(
            handle=self.handle,
            buf_size=sr,
            sr=sr,
            channels=list(range(self.channel_count)),
            dec_fn=self.spin_dec.value,
            scale_fn=lambda: self.spin_scale.value()
        )
        self.acq_thread.data_ready.connect(self.update_plot)
        self.acq_thread.start()

        self.record_active = False
        self.btn_rec.setEnabled(True)

    def on_disconnect(self):
        if self.acq_thread:
            self.acq_thread.stop()
            self.acq_thread = None
        if self.handle:
            try:
                lib.DAQ122_StopCollection(self.handle)
                lib.DAQ122_Delete(self.handle)
            except:
                pass
            self.handle = None
        self.btn_conn.setEnabled(True)
        self.btn_disc.setEnabled(False)
        self.lbl_stat.setText("Status: Disconnected")
        self.statusBar().showMessage("Disconnected", 2000)

    def _update_visibility(self):
        for i, cb in enumerate(self.checks):
            self.raw_curves[i].setVisible(cb.isChecked())

    def start_record(self):
        if not self.handle:
            self.statusBar().showMessage("Connect first", 3000)
            return
        self.rec_ch = [i for i, cb in enumerate(self.checks) if cb.isChecked()]
        if not self.rec_ch:
            self.statusBar().showMessage("No channel selected", 3000)
            return
        ds_sr = self.cmb_sr.currentData() / self.spin_dec.value()
        total = int(ds_sr * self.spin_dur.value())
        self.rec_dur_samples = total
        self.rec_bufs = {ch: [] for ch in self.rec_ch}
        self.rec_count = 0
        self.rec_fmt = self.cmb_fmt.currentText()
        self.rec_start_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.record_active = True
        self.btn_rec.setEnabled(False)
        self.statusBar().showMessage("Recording...", 2000)

    def update_plot(self, data_dict, ds_sr):
        for ch, arr in data_dict.items():
            if self.raw_curves[ch].isVisible():
                t = np.arange(len(arr)) / ds_sr
                self.raw_curves[ch].setData(t, arr)
            mn, mx, me, inst = arr.min(), arr.max(), arr.mean(), arr[-1]
            for col, val in enumerate((mn, mx, me, inst)):
                item = QTableWidgetItem(f"{val:.6f}")
                item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(ch, col, item)
            if self.record_active and ch in self.rec_ch and self.rec_count < self.rec_dur_samples:
                self.rec_bufs[ch].append(arr)
        if self.record_active:
            self.rec_count += len(next(iter(data_dict.values())))
            if self.rec_count >= self.rec_dur_samples:
                self.finish_record()

    def finish_record(self):
        ds_sr = self.cmb_sr.currentData() / self.spin_dec.value()
        times = np.arange(self.rec_dur_samples) / ds_sr
        df = pd.DataFrame({'Time_s': times})
        for ch in self.rec_ch:
            data = np.concatenate(self.rec_bufs[ch])[:self.rec_dur_samples]
            df[f"CH{ch}"] = data

        os.makedirs("record", exist_ok=True)
        ext = 'xlsx' if self.rec_fmt == 'excel' else 'csv'
        fname = os.path.join("record", f"record_{self.rec_start_str}.{ext}")

        # Show progress bar
        if ext == 'csv':
            total_rows = len(df)
            chunk_size = 1000
            total_chunks = math.ceil(total_rows / chunk_size)
            self.save_progress.setMaximum(total_chunks)
            self.save_progress.setVisible(True)
            with open(fname, 'w', newline='') as f:
                df.head(0).to_csv(f, index=False)
            for i, start in enumerate(range(0, total_rows, chunk_size)):
                end = min(start + chunk_size, total_rows)
                df.iloc[start:end].to_csv(fname, mode='a', header=False, index=False)
                self.save_progress.setValue(i+1)
                QApplication.processEvents()
        else:
            self.save_progress.setMaximum(0)
            self.save_progress.setVisible(True)
            df.to_excel(fname, index=False)
            self.save_progress.setMaximum(1)
            self.save_progress.setValue(1)

        self.statusBar().showMessage(f"Saved: {fname}", 5000)
        self.save_progress.setVisible(False)
        self.record_active = False
        self.btn_rec.setEnabled(True)

    def closeEvent(self, ev):
        self.on_disconnect()
        ev.accept()

    def setDarkPalette(self):
        dark, dis = QColor(45,49,57), QColor(127,127,127)
        p = QPalette()
        p.setColor(QPalette.Window, dark)
        p.setColor(QPalette.WindowText, Qt.white)
        p.setColor(QPalette.Base, QColor(30,33,38))
        p.setColor(QPalette.AlternateBase, dark)
        p.setColor(QPalette.Text, Qt.white)
        p.setColor(QPalette.Button, dark)
        p.setColor(QPalette.ButtonText, Qt.white)
        p.setColor(QPalette.Highlight, QColor(38,79,120))
        p.setColor(QPalette.HighlightedText, Qt.white)
        p.setColor(QPalette.Disabled, QPalette.Text, dis)
        QApplication.setPalette(p)
        self.setStyleSheet("""
            QPushButton{background:#3A3F4B;color:white;border:1px solid #50555F;border-radius:4px;padding:6px;}
            QPushButton:hover{background:#50555F;}
            QCheckBox{color:#D7D7D7;}
            QComboBox,QSpinBox,QDoubleSpinBox{background:#2D3139;color:#D7D7D7;border:1px solid #3A3F4B;border-radius:4px;padding:2px 6px;}
            QGroupBox{border:1px solid #3A3F4B;color:#D7D7D7;margin-top:12px;padding:6px;border-radius:6px;}
            QGroupBox::title{subcontrol-origin:margin;subcontrol-position:top center;padding:0 5px;}
            QTableWidget{background:#2D3139;color:#D7D7D7;gridline-color:#444;}
            QHeaderView::section{background:#3A3F4B;color:#D7D7D7;border:1px solid #50555F;padding:4px;}
            QProgressBar{background:#3A3F4B;color:white;border:1px solid #50555F;border-radius:4px;text-align:center;}
            QProgressBar::chunk{background:#2672FF;}
            QStatusBar{background:#2D3139;color:#D7D7D7;}
        """)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec_())
