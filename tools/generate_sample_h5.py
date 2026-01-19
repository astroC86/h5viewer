import h5py
import numpy as np
import os

def generate_samples():
    os.makedirs("sample_data", exist_ok=True)
    
    file_a = "sample_data/sample_A.h5"
    file_b = "sample_data/sample_B.h5"
    
    # Create File A
    with h5py.File(file_a, "w") as f:
        g1 = f.create_group("measurements")
        g2 = f.create_group("calibration")
        
        # 1D Dataset
        x = np.linspace(0, 10, 100)
        y = np.sin(x)
        d1 = g1.create_dataset("sine_wave", data=y)
        d1.attrs["units"] = "volts"
        d1.attrs["sensor_id"] = "S1"
        
        # 2D Dataset (Heatmap)
        img = np.random.normal(size=(128, 128))
        # Add a pattern
        xx, yy = np.meshgrid(np.linspace(-3, 3, 128), np.linspace(-3, 3, 128))
        img += np.exp(-(xx**2 + yy**2)) * 5
        d2 = g1.create_dataset("heatmap_2d", data=img)
        d2.attrs["type"] = "image"
        
        # 3D Dataset
        # (Time, Y, X)
        frames = 30
        stack = np.zeros((frames, 64, 64))
        for i in range(frames):
            stack[i] = np.random.normal(size=(64, 64)) + i * 0.1
        d3 = g1.create_dataset("video_3d", data=stack)
        d3.attrs["fps"] = 10
        
        # Hierarchy test
        g2.create_dataset("offset", data=np.array([1.2, 3.4]))
        
    print(f"Generated {file_a}")
    
    # Create File B (Modified version of A)
    with h5py.File(file_b, "w") as f:
        g1 = f.create_group("measurements")
        g2 = f.create_group("calibration")
        
        # 1D Dataset (Diff: slight shift)
        x = np.linspace(0, 10, 100)
        y = np.sin(x + 0.1) # Phase shift
        d1 = g1.create_dataset("sine_wave", data=y)
        d1.attrs["units"] = "volts"
        
        # 2D Dataset (Diff: intensity change)
        img = np.random.normal(size=(128, 128))
        xx, yy = np.meshgrid(np.linspace(-3, 3, 128), np.linspace(-3, 3, 128))
        img += np.exp(-(xx**2 + yy**2)) * 4 # Peak is 4 instead of 5
        d2 = g1.create_dataset("heatmap_2d", data=img)
        
        # 3D Dataset (Same data, just noise diff)
        # We need to read A's data to modify it slightly, or re-generate similar
        # Let's re-generate but with different noise
        stack = np.zeros((frames, 64, 64))
        for i in range(frames):
            stack[i] = np.random.normal(size=(64, 64)) + i * 0.1 + 0.5 # Offset
        d3 = g1.create_dataset("video_3d", data=stack)
        
        # Missing dataset in B
        # calibration/offset is NOT created here to test missing case
        
        # Extra dataset in B
        g2.create_dataset("gain", data=np.array([10.0]))

    print(f"Generated {file_b}")

if __name__ == "__main__":
    generate_samples()
