# HDF5 Visualizer & Diff Tool

A pure-Python GUI application to explore, visualize, and diff HDF5 files locally. Built with PySide6 and pyqtgraph.

## Features
- **HDF5 Explorer**: Tree view navigation.
- **Visualization**: Line plots and Heatmaps with interactive slicing for N-D datasets.
- **Diff Mode**: Element-wise subtraction between two files (A - B).
- **Inspection**: View metadata and attributes.

## Installation

```bash
# Recommended: Create a virtual environment
python -m venv .env
source .env/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Usage

1. **Generate Sample Data** (Optional)
   ```bash
   python tools/generate_sample_h5.py
   ```
   This creates `sample_data/sample_A.h5` and `sample_data/sample_B.h5`.

2. **Run the Application**
   ```bash
   python -m app.main
   ```

3. **Workflow**
   - Click **Open A** to load the first file.
   - Click **Open B** to load the second file.
   - Navigate the tree in the sidebar.
   - Switch to **Diff** tab to see the difference between the selected dataset in A and its counterpart in B.

## Dependencies
- PySide6
- h5py
- numpy
- pyqtgraph

## Screenshots


File dataset diff:

![](./res/1.png)

Multi-file diff across 2 folders (files must of be the same name): 

![](./res/2.png)

## Disclamer 

**Vibe coded** by Gemini, I take absolutely no responsibility, I made this tool for myself to be able to diff between a large number of checkpoint hdf5 files and visually inspect the locations of the diff
