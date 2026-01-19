from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                               QLineEdit, QTreeView, QLabel, QFileDialog, QToolButton)
from PySide6.QtCore import Signal, Slot, QSize, Qt
from PySide6.QtGui import QIcon, QAction
from app.core.manager import Hdf5Manager
from app.ui.tree_model import Hdf5TreeModel

class Sidebar(QWidget):
    file_opened = Signal(str, str) # key ("A" or "B"), filepath
    dataset_selected = Signal(str, str) # key ("A" or "B"), path inside h5

    def __init__(self, parent=None):
        super().__init__(parent)
        self.manager = Hdf5Manager()
        self.setup_ui()
        self.models = {"A": None, "B": None}
        self.current_view_key = "A" # Which file tree is currently visible

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Header / Toolbar
        header_layout = QHBoxLayout()
        self.btn_open_a = QPushButton("Open A")
        self.btn_open_a.clicked.connect(lambda: self.open_file_dialog("A"))
        
        self.btn_open_b = QPushButton("Open B")
        self.btn_open_b.clicked.connect(lambda: self.open_file_dialog("B"))
        
        header_layout.addWidget(self.btn_open_a)
        header_layout.addWidget(self.btn_open_b)
        layout.addLayout(header_layout)

        # File Status / Switcher (if both open)
        self.status_label = QLabel("No files loaded")
        layout.addWidget(self.status_label)
        
        # Search
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Search...")
        # TODO: Implement proxy model for filtering
        layout.addWidget(self.search_bar)

        # Tree View
        self.tree = QTreeView()
        self.tree.setHeaderHidden(True)
        self.tree.clicked.connect(self.on_item_clicked)
        layout.addWidget(self.tree)
        
        # "View Source" toggle if B is loaded? 
        # For now let's keep it simple: Show tree of A by default.
        # Maybe tabs for trees? Or a combobox to switch tree view?
        self.tree_selector = QHBoxLayout()
        self.btn_view_a = QPushButton("View A")
        self.btn_view_a.setCheckable(True)
        self.btn_view_a.setChecked(True)
        self.btn_view_a.clicked.connect(lambda: self.switch_tree_view("A"))
        
        self.btn_view_b = QPushButton("View B")
        self.btn_view_b.setCheckable(True)
        self.btn_view_b.clicked.connect(lambda: self.switch_tree_view("B"))
        
        self.tree_selector.addWidget(self.btn_view_a)
        self.tree_selector.addWidget(self.btn_view_b)
        layout.addLayout(self.tree_selector)

    def open_file_dialog(self, key):
        fname, _ = QFileDialog.getOpenFileName(self, f"Open HDF5 File {key}", "", "HDF5 Files (*.h5 *.hdf5)")
        if fname:
            self.load_file(key, fname)

    def load_file(self, key, fname):
        f = self.manager.open_file(fname, key)
        if f:
            self.models[key] = Hdf5TreeModel(f)
            self.file_opened.emit(key, fname)
            
            # Update UI to reflect loaded file
            label_text = ""
            file_a = self.manager.get_file("A")
            file_b = self.manager.get_file("B")
            
            if file_a: label_text += f"A: {file_a.filename.split('/')[-1]} "
            if file_b: label_text += f"B: {file_b.filename.split('/')[-1]}"
            self.status_label.setText(label_text)

            # Switch view to the newly loaded file
            self.switch_tree_view(key)

    def switch_tree_view(self, key):
        self.current_view_key = key
        
        if self.models.get(key):
            self.tree.setModel(self.models[key])
        else:
            self.tree.setModel(None)
            
        self.btn_view_a.setChecked(key == "A")
        self.btn_view_b.setChecked(key == "B")
        self.btn_view_b.setEnabled(self.models["B"] is not None)

    def on_item_clicked(self, index):
        model = self.models.get(self.current_view_key)
        if model:
            path = model.get_path(index)
            # Emit signal
            self.dataset_selected.emit(self.current_view_key, path)
