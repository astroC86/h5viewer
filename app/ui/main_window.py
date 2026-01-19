from PySide6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QSplitter, 
                               QTabWidget, QVBoxLayout, QLabel)
from PySide6.QtCore import Qt
from app.ui.sidebar import Sidebar
from app.ui.inspect_view import InspectView
from app.ui.plot_view import PlotView
from app.ui.analysis_view import AnalysisView

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HDF5 Visualizer & Diff")
        self.resize(1200, 800)
        
        # Central widget and layout
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Splitter to allow resizing sidebar
        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter)
        
        # Sidebar
        self.sidebar = Sidebar()
        splitter.addWidget(self.sidebar)
        
        # Main Content Area
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        
        # Breadcrumb / Header
        self.header_label = QLabel("Select a dataset")
        self.header_label.setStyleSheet("padding: 10px; font-weight: bold; background: #eee;")
        content_layout.addWidget(self.header_label)
        
        # Tabs (Display, Inspect, Diff, Analysis)
        self.tabs = QTabWidget()
        content_layout.addWidget(self.tabs)
        
        # Real Views
        self.display_view = PlotView(is_diff=False)
        self.inspect_view = InspectView()
        self.diff_view = PlotView(is_diff=True)
        self.analysis_view = AnalysisView()
        
        self.tabs.addTab(self.display_view, "Display")
        self.tabs.addTab(self.inspect_view, "Inspect")
        self.tabs.addTab(self.diff_view, "Diff")
        self.tabs.addTab(self.analysis_view, "Analysis")
        
        splitter.addWidget(content_widget)
        splitter.setStretchFactor(1, 1) # Give content more space
        splitter.setSizes([300, 900])

        # Connect signals
        self.sidebar.dataset_selected.connect(self.on_dataset_selected)

    def on_dataset_selected(self, key, path):
        self.header_label.setText(f"File {key} > {path}")
        
        # Update Display
        self.display_view.set_dataset(key, path)
        
        # Update Inspect
        self.inspect_view.switch_dataset(key, path)
        
        # Update Diff
        # Refinement: Diff needs to know which slot this dataset goes to.
        # If we selected something in File A, it becomes Diff A.
        # If we selected something in File B, it becomes Diff B.
        if key == "A":
            self.diff_view.current_key = "A"
            self.diff_view.current_path = path
            # Try to auto-pair if B loaded?
            # PlotView.set_dataset handles basic update, but for diff we might want explicit "set_a" "set_b"
            # But PlotView.set_dataset implementation for diff sets target to same path.
            self.diff_view.set_dataset("A", path)
        elif key == "B":
             self.diff_view.target_key = "B"
             self.diff_view.target_path = path
             # Need to trigger refresh if A is already set
             if self.diff_view.current_path:
                 self.diff_view.refresh_data()

