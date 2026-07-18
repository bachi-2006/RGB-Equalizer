# ⌨️ RGB Keyboard Equalizer & HID Controller

A set of Python scripts designed to scan for connected HID (Human Interface Device) keyboard backlight controllers (particularly on MSI laptops) and dynamically drive key illumination using real-time audio input.

---

## ✨ Scripts

### 1. [scan_hid.py](file:///c:/Kaboom!/Projects/RGB/scan_hid.py)
Scans and registers all connected HID devices. It compares vendor IDs against known MSI, SteelSeries, Chicony, and ITE Technologies hardware to identify potential built-in keyboard controller endpoints, reporting on output and feature descriptor configurations.

### 2. [rgb_equalizer.py](file:///c:/Kaboom!/Projects/RGB/rgb_equalizer.py)
Captures real-time audio output/microphone streams and converts the frequency spectrum using Fast Fourier Transform (FFT). It translates these audio frequencies into raw lighting packets and transmits them directly to the hardware controller to turn your keyboard backlighting into a live audio equalizer.

---

## 🛠️ Tech Stack

- **Language**: Python
- **HID Communication**: `pywinusb`
- **Audio Capture / Math**: `pyaudio` (or related audio stream API), `numpy` (FFT analysis)

---

## ⚙️ Installation & Usage

1. Install system requirements and Python dependencies:
   ```bash
   pip install pywinusb numpy pyaudio
   ```
   *(Note: PyAudio may require building tools or pre-compiled wheels depending on the system environment).*

2. Scan for connected backlighting targets:
   ```bash
   python scan_hid.py
   ```

3. Run the equalizer (make sure to specify target parameters/VID/PID matching the scanned device):
   ```bash
   python rgb_equalizer.py
   ```
