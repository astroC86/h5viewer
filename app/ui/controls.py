from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLabel, 
                               QSlider, QComboBox, QSpinBox)
from PySide6.QtCore import Signal, Qt

class DimensionSlider(QWidget):
    """
    A single slider for one dimension (e.g. D0).
    Label | Slider | SpinBox | [Range Label]
    """
    value_changed = Signal(int)

    def __init__(self, dim_index, dim_size, name="D"):
        super().__init__()
        self.dim_index = dim_index
        self.dim_size = dim_size
        self.name = name
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.label = QLabel(f"{name}{dim_index}:")
        layout.addWidget(self.label)
        
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, dim_size - 1)
        self.slider.valueChanged.connect(self._on_slider_change)
        layout.addWidget(self.slider)
        
        self.spinbox = QSpinBox()
        self.spinbox.setRange(0, dim_size - 1)
        self.spinbox.valueChanged.connect(self._on_spin_change)
        layout.addWidget(self.spinbox)
        
        self.max_label = QLabel(f"/ {dim_size - 1}")
        layout.addWidget(self.max_label)
        
    def _on_slider_change(self, val):
        self.spinbox.blockSignals(True)
        self.spinbox.setValue(val)
        self.spinbox.blockSignals(False)
        self.value_changed.emit(val)

    def _on_spin_change(self, val):
        self.slider.blockSignals(True)
        self.slider.setValue(val)
        self.slider.blockSignals(False)
        self.value_changed.emit(val)

class DimensionalControls(QWidget):
    """
    Manages selection of X/Y axes and sliders for remaining dimensions.
    """
    slice_changed = Signal(tuple) # Emits slicing args (x_axis, y_axis, list of indices)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.shape = ()
        self.active_sliders = {} # dim_index -> widget
        self.x_dim = 0
        self.y_dim = 1
        
        # Axis Selectors
        self.axis_layout = QHBoxLayout()
        self.combo_x = QComboBox()
        self.combo_y = QComboBox()
        self.combo_x.currentIndexChanged.connect(self.update_axes)
        self.combo_y.currentIndexChanged.connect(self.update_axes)
        self.axis_layout.addWidget(QLabel("X Axis:"))
        self.axis_layout.addWidget(self.combo_x)
        self.axis_layout.addWidget(QLabel("Y Axis:"))
        self.axis_layout.addWidget(self.combo_y)
        self.layout.addLayout(self.axis_layout)
        
        # Sliders container
        self.sliders_layout = QVBoxLayout()
        self.layout.addLayout(self.sliders_layout)
        
        self.current_indices = []

    def set_shape(self, shape):
        self.shape = shape
        self.current_indices = [0] * len(shape)
        
        self.combo_x.blockSignals(True)
        self.combo_y.blockSignals(True)
        self.combo_x.clear()
        self.combo_y.clear()
        
        dims = [str(i) for i in range(len(shape))]
        self.combo_x.addItems(dims)
        self.combo_y.addItems(dims)
        
        # Default defaults
        if len(shape) >= 2:
            self.combo_x.setCurrentIndex(len(shape) - 1) # Last dim is usually Width/X in Image
            self.combo_y.setCurrentIndex(len(shape) - 2)
        elif len(shape) == 1:
            self.combo_x.setCurrentIndex(0)
            self.combo_y.setEnabled(False)
            
        self.combo_x.blockSignals(False)
        self.combo_y.blockSignals(False)
        
        self.update_axes()

    def update_axes(self):
        self.x_dim = self.combo_x.currentIndex()
        self.y_dim = self.combo_y.currentIndex()
        
        # Rebuild sliders
        # Remove old
        while self.sliders_layout.count():
            item = self.sliders_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.active_sliders = {}
        
        # Create sliders for all dims EXCEPT x and y
        for i, size in enumerate(self.shape):
            if i != self.x_dim and (i != self.y_dim or len(self.shape) == 1):
                slider = DimensionSlider(i, size)
                slider.value_changed.connect(lambda val, idx=i: self.on_slider_change(idx, val))
                # Restore previous value if exists
                if i < len(self.current_indices):
                    slider.slider.setValue(self.current_indices[i])
                
                self.sliders_layout.addWidget(slider)
                self.active_sliders[i] = slider
        
        self.emit_change()

    def on_slider_change(self, idx, val):
        self.current_indices[idx] = val
        self.emit_change()

    def emit_change(self):
        # We need to construct the slicer object for numpy/h5py
        # But here we just return the config: (x_dim, y_dim, current_indices)
        self.slice_changed.emit((self.x_dim, self.y_dim, list(self.current_indices)))
