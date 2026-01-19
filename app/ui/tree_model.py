from PySide6.QtCore import QAbstractItemModel, QModelIndex, Qt
from PySide6.QtGui import QIcon
import h5py
import os

class Hdf5Item:
    def __init__(self, name, h5_obj, parent=None, path="/"):
        self.name = name
        self.h5_obj = h5_obj # h5py Group or Dataset
        self.parent = parent
        self.children = []
        self.populated = False
        self.path = path # Full h5 path

    def append_child(self, item):
        self.children.append(item)

    def child(self, row):
        # Lazy populate
        if not self.populated and isinstance(self.h5_obj, h5py.Group):
            self.populate()
        
        if 0 <= row < len(self.children):
            return self.children[row]
        return None

    def child_count(self):
        if not self.populated and isinstance(self.h5_obj, h5py.Group):
            # We don't want to fully populate just to get count if we can avoid it, 
            # but usually we assume if queried we might as well populate, 
            # OR we return len(self.h5_obj) if we trust h5py len.
            # However, for the tree, we need actual item objects.
            # So let's lazy populate.
            self.populate()
        return len(self.children)

    def row(self):
        if self.parent:
            return self.parent.children.index(self)
        return 0

    def column_count(self):
        return 1

    def data(self, column):
        if column == 0:
            return self.name
        return None

    def populate(self):
        if self.populated:
            return
        
        # We need to sort keys to have stable order
        try:
            keys = sorted(self.h5_obj.keys())
            for key in keys:
                obj = self.h5_obj[key]
                full_path = self.path + "/" + key if self.path != "/" else "/" + key
                item = Hdf5Item(key, obj, self, full_path)
                self.append_child(item)
        except Exception as e:
            # Handle closed file or link errors
            print(f"Error populating {self.name}: {e}")
            
        self.populated = True


class Hdf5TreeModel(QAbstractItemModel):
    def __init__(self, h5_file, parent=None):
        super().__init__(parent)
        self.h5_file = h5_file
        self.root_item = Hdf5Item("Root", h5_file, path="/") # "Root" is invisible usually

    def index(self, row, column, parent=QModelIndex()):
        if not self.hasIndex(row, column, parent):
            return QModelIndex()

        if not parent.isValid():
            parent_item = self.root_item
        else:
            parent_item = parent.internalPointer()

        child_item = parent_item.child(row)
        if child_item:
            return self.createIndex(row, column, child_item)
        
        return QModelIndex()

    def parent(self, index):
        if not index.isValid():
            return QModelIndex()

        child_item = index.internalPointer()
        parent_item = child_item.parent

        if parent_item == self.root_item:
            return QModelIndex()

        return self.createIndex(parent_item.row(), 0, parent_item)

    def rowCount(self, parent=QModelIndex()):
        if parent.column() > 0:
            return 0

        if not parent.isValid():
            parent_item = self.root_item
        else:
            parent_item = parent.internalPointer()

        return parent_item.child_count()

    def columnCount(self, parent=QModelIndex()):
        return 1

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None

        item = index.internalPointer()

        if role == Qt.DisplayRole:
            return item.data(index.column())
        
        # Add decoration role for icons if needed (Folder vs Dataset)
        if role == Qt.DecorationRole:
            # Placeholder: return an icon based on type
            pass

        return None

    def headerData(self, section, orientation, role):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return "Name"
        return None

    def get_path(self, index):
        if not index.isValid():
            return None
        return index.internalPointer().path

    def get_h5_object(self, index):
        if not index.isValid():
            return None
        return index.internalPointer().h5_obj
