from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                               QComboBox, QCheckBox, QLabel, QStackedWidget)
from PySide6.QtCore import Slot, Qt, Signal
import pyqtgraph as pg
import numpy as np
import h5py
from app.core.manager import Hdf5Manager, SliceTask, DiffTask
from app.ui.controls import DimensionalControls
import threading

class PlotView(QWidget):

    data_ready_signal = Signal(object)

    def __init__(self, parent=None, is_diff=False):
        super().__init__(parent)
        self.is_diff = is_diff
        self.manager = Hdf5Manager()
        
        # State
        self.current_key = "A"
        self.target_key = "B"
        self.current_path = None
        self.target_path = None # For diff
        self.data_cache = None
        self.shape = ()
        
        self.data_ready_signal.connect(self.update_plot_data)

        self.setup_ui()

    def setup_ui(self):
        self.layout = QVBoxLayout(self)
        
        # Controls Row
        self.controls_layout = QHBoxLayout()
        
        # Plot Mode
        self.controls_layout.addWidget(QLabel("Mode:"))
        self.combo_mode = QComboBox()
        self.combo_mode.addItems(["Line", "Heatmap", "Matrix"])
        self.combo_mode.currentIndexChanged.connect(self.update_view_mode)
        self.controls_layout.addWidget(self.combo_mode)
        
        # Colormap (Viridis, Plasma, etc.)
        self.controls_layout.addWidget(QLabel("CMap:"))
        self.combo_cmap = QComboBox()
        self.combo_cmap.addItems(["viridis", "plasma", "inferno", "magma", "CET-L1"])
        self.combo_cmap.currentIndexChanged.connect(self.update_cmap)
        self.controls_layout.addWidget(self.combo_cmap)

        # Scale
        self.check_log = QCheckBox("Log Scale")
        self.check_log.stateChanged.connect(self.update_plot)
        self.controls_layout.addWidget(self.check_log)
        
        self.check_grid = QCheckBox("Grid")
        self.check_grid.stateChanged.connect(self.toggle_grid)
        self.controls_layout.addWidget(self.check_grid)

        # Diff Specific
        if self.is_diff:
            self.combo_op = QComboBox()
            self.combo_op.addItems(["A - B", "B - A", "|A - B|"])
            self.combo_op.currentIndexChanged.connect(self.refresh_data)
            self.controls_layout.addWidget(self.combo_op)

        self.layout.addLayout(self.controls_layout)

        # Center Plot Area
        self.stack = QStackedWidget()
        
        # 1. Line Plot
        self.plot_widget = pg.PlotWidget()
        self.stack.addWidget(self.plot_widget)
        
        # 2. Heatmap (ImageView is better for images than PlotWidget+ImageItem for basic usage, 
        # but to have strict axes control we might want PlotWidget + ImageItem. 
        # Let's use PlotWidget + ImageItem to keep consistent axes.)
        self.heatmap_widget = pg.PlotWidget()
        self.image_item = pg.ImageItem()
        self.heatmap_widget.addItem(self.image_item)
        
        # Add Colorbar (HistogramLUTItem) needs a GraphicsLayoutWidget usually, 
        # but we can try to add it next to plot.
        # Simplest: Use GraphicsLayoutWidget for Heatmap view
        self.glw = pg.GraphicsLayoutWidget()
        self.heatmap_plot = self.glw.addPlot()
        self.heatmap_item = pg.ImageItem()
        # Initialize with placeholder to avoid pyqtgraph crash when rendering empty image
        self.heatmap_item.setImage(np.zeros((10, 10), dtype=np.float32))
        self.heatmap_plot.addItem(self.heatmap_item)
        self.hist_lut = pg.HistogramLUTItem()
        self.hist_lut.setImageItem(self.heatmap_item)
        self.glw.addItem(self.hist_lut)
        self.stack.addWidget(self.glw)

        # 3. Matrix (Text helper? Or QTableView? Let's skip Matrix for now or just put placeholder)
        self.matrix_placeholder = QLabel("Matrix View (Not implemented yet)")
        self.matrix_placeholder.setAlignment(Qt.AlignCenter)
        self.stack.addWidget(self.matrix_placeholder)

        self.layout.addWidget(self.stack)

        # Dimensional Controls
        self.dim_controls = DimensionalControls()
        self.dim_controls.slice_changed.connect(self.on_slice_changed)
        self.layout.addWidget(self.dim_controls)
        
        # Initial Config
        self.update_view_mode(0)

    @Slot(str, str)
    def set_dataset(self, key, path):
        self.current_key = key
        self.current_path = path 
        
        if self.is_diff:
            # Assume paired path is same by default
            self.target_path = path 
            self.target_key = "B" if key == "A" else "A"
        
        # Fetch object and check if it's a Dataset (not a Group)
        obj = self.manager.get_object(key, path)
        if obj is None:
            self.shape = ()
            return
        
        # Only proceed if it's a Dataset
        if not isinstance(obj, h5py.Dataset):
            # It's a Group, ignore
            return
        
        dset = obj
        self.shape = dset.shape
        self.dim_controls.set_shape(self.shape)
        
        # Auto select mode
        if len(self.shape) == 1:
            self.combo_mode.setCurrentIndex(0) # Line
        else:
            self.combo_mode.setCurrentIndex(1) # Heatmap

        # Refresh data
        # The dim_controls will emit slice_changed on set_shape with defaults

    def on_slice_changed(self, slice_info):
        # slice_info = (x_dim, y_dim, indices)
        self.refresh_data(slice_info)

    def refresh_data(self, slice_info=None):
        if not self.current_path:
            return

        if slice_info is None:
            # Reconstruct from controls?
            # Easier to just wait for signal or store state
            return

        x_dim, y_dim, indices = slice_info
        
        # Construct slice object
        # indices has value for every dim. We must use slice(None) for x_dim and y_dim
        slices = []
        for i in range(len(self.shape)):
            if i == x_dim or (i == y_dim and len(self.shape) > 1):
                slices.append(slice(None))
            else:
                slices.append(indices[i])
        
        slicing_args = tuple(slices)

        # Launch background task
        if self.is_diff:
            task = DiffTask(self.current_path, self.target_path, slicing_args, 
                            self.on_data_ready, self.on_error)
        else:
            task = SliceTask(self.current_path, self.current_key, slicing_args, 
                             self.on_data_ready, self.on_error)
        
        self.manager.thread_pool.start(task)

    def on_data_ready(self, data):
        # Update Plot on Main Thread
        # Since we use QRunnable which runs in thread, we can't update UI directly unless we use signals
        # or invokeMethod. But here we are in a method passed as callback which runs in the thread.
        # We MUST emit specific signal or use QMetaObject.invokeMethod.
        # Simpler: Make Worker emit a signal. 
        # BUT manager.py is using QRunnable.
        # Let's assume we fix manager.py to use Signals or we use invokeMethod here.
        
        # For this prototype, I will use QMetaObject.invokeMethod de-facto via a Signal wrapper 
        # defined on THIS class to bounce back to main thread.
        # But wait, I'm inside the task callback.
        # I'll create a signal on PlotView and emit it? No, emitting from thread is fine.
        self.data_ready_signal.emit(data)
    
    def on_error(self, err_msg):
        print(f"Error: {err_msg}")

    def update_plot_data(self, data):
        if data is None: return
        self.data_cache = data
        self.update_plot()

    def update_plot(self):
        data = self.data_cache
        if data is None: return

        mode_idx = self.combo_mode.currentIndex()
        
        if mode_idx == 0: # Line
            self.plot_widget.clear()
            if data.ndim == 1:
                self.plot_widget.plot(data)
            elif data.ndim == 2:
                 # Flatten or just plot first row?
                 # ideally strict logic forbids 2D in line plot or plots multiple lines
                 # For now, plot simple
                 self.plot_widget.plot(data.flatten(), pen='y')
            if self.check_log.isChecked():
                self.plot_widget.setLogMode(y=True)
            else:
                 self.plot_widget.setLogMode(y=False)

        elif mode_idx == 1: # Heatmap
            if data.ndim == 2:
                # Transpose needed? pyqtgraph usually is col-major or row-major confusion
                # ImageItem expects (w, h). Numpy is (h, w). So usually transpose.
                self.heatmap_item.setImage(data.T) # autoLevels=True
            else:
                pass 
            
            # Apply cmap?
            # self.hist_lut.gradient.setColorMap(...)

    def update_view_mode(self, index):
        self.stack.setCurrentIndex(index)
        self.update_plot()
        
    def update_cmap(self, index):
        cmap_name = self.combo_cmap.currentText()
        try:
            # Get the colormap from pyqtgraph
            cmap = pg.colormap.get(cmap_name)
            # Apply to the HistogramLUTItem gradient
            self.hist_lut.gradient.setColorMap(cmap)
        except Exception as e:
            print(f"Error setting colormap {cmap_name}: {e}")
    
    def toggle_grid(self, state):
        self.plot_widget.showGrid(x=state, y=state)
        # heatmap grid? usually ViewBox

