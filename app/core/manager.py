import h5py
import threading
from PySide6.QtCore import QObject, Signal, QRunnable, QThreadPool
import numpy as np
import logging

class Hdf5Manager(QObject):
    """
    Manages open HDF5 files and provides methods to access data safely.
    Uses QThreadPool for heavy operations.
    """
    error_occurred = Signal(str)
    
    _instance = None
    
    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(Hdf5Manager, cls).__new__(cls, *args, **kwargs)
        return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized'):
            return
        super().__init__()
        self._initialized = True
        self.files = {} # path -> h5py.File
        self.thread_pool = QThreadPool.globalInstance()
        # Max threads = ideal thread count
        
        # Lock for accessing self.files (though read access to h5py is serialized internally usually)
        # Use RLock (reentrant lock) so that open_file can call close_file without deadlock
        self.lock = threading.RLock()

    def open_file(self, path, key="A"):
        """Opens an HDF5 file and stores it under the given key (A or B)."""
        with self.lock:
            if key in self.files:
                self.close_file(key)
            
            try:
                # 'r' mode, swmr=True if possible could be nice but let's stick to standard 'r'
                f = h5py.File(path, 'r') 
                self.files[key] = f
                return f
            except Exception as e:
                self.error_occurred.emit(f"Failed to open {path}: {str(e)}")
                return None

    def close_file(self, key):
        with self.lock:
            if key in self.files:
                try:
                    self.files[key].close()
                except Exception as e:
                    logging.error(f"Error closing file {key}: {e}")
                del self.files[key]

    def get_file(self, key):
        with self.lock:
            return self.files.get(key)
    
    def get_dataset(self, key, path):
        f = self.get_file(key)
        if f and path in f:
            return f[path]
        return None

    def get_object(self, key, path):
        f = self.get_file(key)
        if f and path in f:
            return f[path]
        return None

class SliceTask(QRunnable):
    """
    Background task to read a slice from a dataset.
    Signals are not available directly on QRunnable, so we pass a callback or use a QObject wrapper.
    But to keep it simple with PySide signals, we can wrap logic or use a Worker class.
    We will use a callback approach here for simplicity or a custom Signal carrier.
    """
    def __init__(self, dataset_path, file_key, slicing_args, callback_success, callback_error):
        super().__init__()
        self.dataset_path = dataset_path
        self.file_key = file_key
        self.slicing_args = slicing_args
        self.callback_success = callback_success
        self.callback_error = callback_error
        self.manager = Hdf5Manager()

    def run(self):
        try:
            dset = self.manager.get_dataset(self.file_key, self.dataset_path)
            if dset is None:
                raise ValueError(f"Dataset {self.dataset_path} not found in {self.file_key}")
            
            # Perform slicing
            # slicing_args is a tuple of slices/integers
            data = dset[self.slicing_args]
            
            # Simple downsampling for large 2D slices
            if data.ndim == 2 and data.size > 2_000_000:
                # Stride based on size
                stride_0 = int(np.ceil(data.shape[0] / 1000))
                stride_1 = int(np.ceil(data.shape[1] / 1000))
                data = data[::stride_0, ::stride_1]

            self.callback_success(data)
        except Exception as e:
            self.callback_error(str(e))

class DiffTask(QRunnable):
    def __init__(self, path_a, path_b, slicing_args, callback_success, callback_error):
        super().__init__()
        self.path_a = path_a
        self.path_b = path_b
        self.slicing_args = slicing_args
        self.callback_success = callback_success
        self.callback_error = callback_error
        self.manager = Hdf5Manager()

    def run(self):
        try:
            dset_a = self.manager.get_dataset("A", self.path_a)
            dset_b = self.manager.get_dataset("B", self.path_b)
            
            if dset_a is None or dset_b is None:
                raise ValueError("One of the datasets is missing.")
                
            # Naively assume slicing args apply to both for now (or handle differences in sizing later)
            data_a = dset_a[self.slicing_args]
            data_b = dset_b[self.slicing_args]
            
            # Cast to float64
            # TODO: Handle string types or non-numeric gracefully
            if not np.issubdtype(data_a.dtype, np.number) or not np.issubdtype(data_b.dtype, np.number):
                 raise ValueError("Non-numeric data for diff.")

            data_a = data_a.astype(np.float64)
            data_b = data_b.astype(np.float64)

            # Different shapes? For now, raise error or block diff
            if data_a.shape != data_b.shape:
                raise ValueError(f"Shape mismatch in slice: {data_a.shape} vs {data_b.shape}")

            diff = data_a - data_b
            
            # Downsample diff if large
            if diff.ndim == 2 and diff.size > 2_000_000:
                 stride_0 = int(np.ceil(diff.shape[0] / 1000))
                 stride_1 = int(np.ceil(diff.shape[1] / 1000))
                 diff = diff[::stride_0, ::stride_1]
            
            self.callback_success(diff)

        except Exception as e:
            self.callback_error(str(e))
