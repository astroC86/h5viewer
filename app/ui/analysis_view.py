from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                               QLabel, QFileDialog, QScrollArea, QSplitter,
                               QComboBox, QFrame)
from PySide6.QtCore import Signal, Slot, Qt
import pyqtgraph as pg
import numpy as np
import h5py
import os
from pathlib import Path
from app.core.manager import Hdf5Manager

class StackedDiffPlot(QWidget):
    """A single diff plot row for one file pair."""
    def __init__(self, filename, parent=None):
        super().__init__(parent)
        self.filename = filename
        self.file_a = None
        self.file_b = None
        self.current_dataset_path = None
        
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        
        # Header with filename
        header = QLabel(f"<b>{self.filename}</b>")
        header.setStyleSheet("background: #333; color: white; padding: 4px;")
        layout.addWidget(header)
        
        # Plot area using GraphicsLayoutWidget for heatmap + colorbar
        self.glw = pg.GraphicsLayoutWidget()
        self.plot = self.glw.addPlot()
        self.image_item = pg.ImageItem()
        # Initialize with a placeholder 2D array to avoid pyqtgraph crash
        self.image_item.setImage(np.zeros((10, 10), dtype=np.float32))
        self.plot.addItem(self.image_item)
        self.hist_lut = pg.HistogramLUTItem()
        self.hist_lut.setImageItem(self.image_item)
        self.glw.addItem(self.hist_lut)
        
        layout.addWidget(self.glw)
        
        # Set minimum height so each plot is visible
        self.setMinimumHeight(200)
    
    def set_files(self, path_a, path_b):
        """Open the A and B versions of this file."""
        try:
            self.file_a = h5py.File(path_a, 'r')
            self.file_b = h5py.File(path_b, 'r')
        except Exception as e:
            print(f"Error opening {self.filename}: {e}")
    
    def set_dataset(self, dataset_path):
        """Compute and display diff for the given dataset path."""
        self.current_dataset_path = dataset_path
        
        if self.file_a is None or self.file_b is None:
            return
        
        try:
            if dataset_path not in self.file_a or dataset_path not in self.file_b:
                self.plot.setTitle(f"Dataset not found in both files")
                return
            
            dset_a = self.file_a[dataset_path]
            dset_b = self.file_b[dataset_path]
            
            # Only handle numeric datasets
            if not isinstance(dset_a, h5py.Dataset) or not isinstance(dset_b, h5py.Dataset):
                return
            
            if not np.issubdtype(dset_a.dtype, np.number):
                self.plot.setTitle("Non-numeric")
                return
            
            # Get data (handle N-D by taking first 2D slice)
            data_a = dset_a[()]
            data_b = dset_b[()]
            
            if data_a.shape != data_b.shape:
                self.plot.setTitle(f"Shape mismatch")
                return
            
            # For N-D, take a 2D slice
            while data_a.ndim > 2:
                data_a = data_a[0]
                data_b = data_b[0]
            
            if data_a.ndim == 1:
                # For 1D, just show as a row
                data_a = data_a.reshape(1, -1)
                data_b = data_b.reshape(1, -1)
            
            diff = data_a.astype(np.float64) - data_b.astype(np.float64)
            
            # Downsample if too large
            if diff.size > 500_000:
                stride = int(np.ceil(np.sqrt(diff.size / 500_000)))
                diff = diff[::stride, ::stride]
            
            self.image_item.setImage(diff.T)
            self.plot.setTitle("")
            
        except Exception as e:
            self.plot.setTitle(f"Error: {str(e)[:30]}")
    
    def set_cmap(self, cmap_name):
        """Set colormap for this plot."""
        try:
            cmap = pg.colormap.get(cmap_name)
            self.hist_lut.gradient.setColorMap(cmap)
        except Exception as e:
            print(f"Error setting colormap: {e}")
    
    def close_files(self):
        if self.file_a:
            self.file_a.close()
        if self.file_b:
            self.file_b.close()


class AnalysisView(QWidget):
    """Analysis Mode: Diff multiple files from two folders."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.folder_a = None
        self.folder_b = None
        self.matched_files = []  # List of filenames that exist in both folders
        self.diff_plots = []  # List of StackedDiffPlot widgets
        
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Folder Selection Row
        folder_row = QHBoxLayout()
        
        self.btn_folder_a = QPushButton("Open Folder A")
        self.btn_folder_a.clicked.connect(lambda: self.open_folder("A"))
        folder_row.addWidget(self.btn_folder_a)
        
        self.btn_folder_b = QPushButton("Open Folder B")
        self.btn_folder_b.clicked.connect(lambda: self.open_folder("B"))
        folder_row.addWidget(self.btn_folder_b)
        
        layout.addLayout(folder_row)
        
        # Status / Info
        self.status_label = QLabel("Select two folders containing HDF5 files with matching names.")
        layout.addWidget(self.status_label)
        
        # Dataset selector (choose which dataset path to diff across all files)
        dataset_row = QHBoxLayout()
        dataset_row.addWidget(QLabel("Dataset:"))
        self.combo_dataset = QComboBox()
        self.combo_dataset.currentTextChanged.connect(self.on_dataset_changed)
        dataset_row.addWidget(self.combo_dataset)
        
        # Colormap selector
        dataset_row.addWidget(QLabel("CMap:"))
        self.combo_cmap = QComboBox()
        self.combo_cmap.addItems(["viridis", "plasma", "inferno", "magma", "CET-L1"])
        self.combo_cmap.currentTextChanged.connect(self.on_cmap_changed)
        dataset_row.addWidget(self.combo_cmap)
        
        layout.addLayout(dataset_row)
        
        # Scrollable area for stacked diff plots
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setSpacing(4)
        self.scroll_area.setWidget(self.scroll_content)
        
        layout.addWidget(self.scroll_area)
    
    def open_folder(self, key):
        folder = QFileDialog.getExistingDirectory(self, f"Select Folder {key}")
        if folder:
            if key == "A":
                self.folder_a = folder
                self.btn_folder_a.setText(f"A: {Path(folder).name}")
            else:
                self.folder_b = folder
                self.btn_folder_b.setText(f"B: {Path(folder).name}")
            
            self.find_matching_files()
    
    def find_matching_files(self):
        """Find HDF5 files that exist in both folders."""
        if not self.folder_a or not self.folder_b:
            return
        
        # Get HDF5 files in each folder
        files_a = set(f for f in os.listdir(self.folder_a) if f.endswith(('.h5', '.hdf5')))
        files_b = set(f for f in os.listdir(self.folder_b) if f.endswith(('.h5', '.hdf5')))
        
        self.matched_files = sorted(files_a & files_b)
        
        self.status_label.setText(f"Found {len(self.matched_files)} matching HDF5 files")
        
        if self.matched_files:
            self.populate_datasets()
            self.create_diff_plots()
    
    def populate_datasets(self):
        """Populate dataset selector from first matched file."""
        if not self.matched_files:
            return
        
        # Open first file to get dataset list
        first_file = os.path.join(self.folder_a, self.matched_files[0])
        try:
            with h5py.File(first_file, 'r') as f:
                datasets = []
                def visitor(name, obj):
                    if isinstance(obj, h5py.Dataset):
                        datasets.append('/' + name)
                f.visititems(visitor)
                
                self.combo_dataset.clear()
                self.combo_dataset.addItems(datasets)
        except Exception as e:
            print(f"Error reading datasets: {e}")
    
    def create_diff_plots(self):
        """Create a stacked diff plot for each matched file."""
        # Clear existing plots
        for plot in self.diff_plots:
            plot.close_files()
            plot.deleteLater()
        self.diff_plots.clear()
        
        # Create new plots
        for filename in self.matched_files:
            path_a = os.path.join(self.folder_a, filename)
            path_b = os.path.join(self.folder_b, filename)
            
            plot_widget = StackedDiffPlot(filename)
            plot_widget.set_files(path_a, path_b)
            
            self.scroll_layout.addWidget(plot_widget)
            self.diff_plots.append(plot_widget)
        
        # Trigger initial dataset selection
        if self.combo_dataset.count() > 0:
            self.on_dataset_changed(self.combo_dataset.currentText())
    
    def on_dataset_changed(self, dataset_path):
        """Update all diff plots when dataset selection changes."""
        for plot in self.diff_plots:
            plot.set_dataset(dataset_path)
    
    def on_cmap_changed(self, cmap_name):
        """Update colormap on all diff plots."""
        for plot in self.diff_plots:
            plot.set_cmap(cmap_name)
