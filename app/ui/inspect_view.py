from PySide6.QtWidgets import (QWidget, QVBoxLayout, QFormLayout, QLabel, QScrollArea, 
                               QTableWidget, QTableWidgetItem, QHeaderView, QGroupBox, QSplitter)
from PySide6.QtCore import Qt, Slot
from app.core.manager import Hdf5Manager
import numpy as np
import h5py

class InspectView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.manager = Hdf5Manager()
        self.current_key = "A"
        self.current_path = None
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # Standard Metadata Group
        self.meta_group = QGroupBox("Dataset Metadata")
        meta_layout = QFormLayout(self.meta_group)
        self.lbl_path = QLabel("-")
        self.lbl_shape = QLabel("-")
        self.lbl_dtype = QLabel("-")
        self.lbl_min = QLabel("-")
        self.lbl_max = QLabel("-")
        
        meta_layout.addRow("Path:", self.lbl_path)
        meta_layout.addRow("Shape:", self.lbl_shape)
        meta_layout.addRow("Dtype:", self.lbl_dtype)
        meta_layout.addRow("Min:", self.lbl_min)
        meta_layout.addRow("Max:", self.lbl_max)
        
        layout.addWidget(self.meta_group)

        # Attributes Table
        self.attrs_group = QGroupBox("Attributes")
        attrs_layout = QVBoxLayout(self.attrs_group)
        self.attrs_table = QTableWidget()
        self.attrs_table.setColumnCount(2)
        self.attrs_table.setHorizontalHeaderLabels(["Key", "Value"])
        self.attrs_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        attrs_layout.addWidget(self.attrs_table)
        
        layout.addWidget(self.attrs_group)
        
        # Diff Info (Optional, visible only in diff mode roughly or just separate section)
        # For now, let's keep it simple. If we are in Diff mode, we might want to show info for both A and B.

    @Slot(str, str)
    def switch_dataset(self, key, path):
        self.current_key = key
        self.current_path = path
        self.update_info()

    def update_info(self):
        self.lbl_path.setText(self.current_path or "-")
        self.lbl_shape.setText("-")
        self.lbl_dtype.setText("-")
        self.lbl_min.setText("-")
        self.lbl_max.setText("-")
        self.attrs_table.setRowCount(0)

        if not self.current_path:
            return

        obj = self.manager.get_object(self.current_key, self.current_path)
        if obj is None:
            self.lbl_path.setText(f"{self.current_path} (Not found)")
            return
        
        # Check if it's a Dataset (not a Group)
        if not isinstance(obj, h5py.Dataset):
            self.lbl_shape.setText("(Group)")
            self.lbl_dtype.setText("-")
            return
        
        dset = obj

        # Basic Info
        self.lbl_shape.setText(str(dset.shape))
        self.lbl_dtype.setText(str(dset.dtype))
        
        # Attributes
        self.attrs_table.setRowCount(len(dset.attrs))
        for i, (k, v) in enumerate(dset.attrs.items()):
            self.attrs_table.setItem(i, 0, QTableWidgetItem(str(k)))
            self.attrs_table.setItem(i, 1, QTableWidgetItem(str(v)))

        # Min/Max (Compute in background?)
        # For now, do it lazily or just for small datasets inline
        if dset.size < 100000:
             try:
                 data = dset[()]
                 if np.issubdtype(dset.dtype, np.number):
                     self.lbl_min.setText(f"{np.min(data)}")
                     self.lbl_max.setText(f"{np.max(data)}")
                 else:
                     self.lbl_min.setText("N/A")
                     self.lbl_max.setText("N/A")
             except Exception as e:
                 self.lbl_min.setText("Error")
        else:
            self.lbl_min.setText("Large dataset (skip)")
            self.lbl_max.setText("Large dataset (skip)")
