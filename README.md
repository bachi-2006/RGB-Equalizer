# 🎹 RGB-Equalizer: Turn Your Keyboard into a 4-Zone Disco! 🕺💃

Ever looked at your keyboard and thought, *"You're nice, but you don't dance enough"*? 

Welcome to **RGB-Equalizer**! This project hijacks your MSI laptop's keyboard backlighting (specifically the MysticLight MS-1565 controller) and turns it into a live, pulsing, real-time audio visualizer. 

If music plays on your computer, your keyboard beats to it. If there's bass, the left side goes red. If there's treble, the right side screams blue. It’s a literal nightclub at your fingertips. 🎛️✨

---

## ⚡ What is this sorcery?

This is a pair of lightweight Python scripts that use math (Fourier Transforms!) and Windows DLL witchcraft to talk directly to your hardware. 

1.  **System Audio Capture (WASAPI)**: We listen to your speakers directly (no cheap microphone echo).
2.  **Fast Fourier Transform (FFT)**: We chop the audio frequencies like a chef slicing onions.
3.  **Rolling Peak Calibration**: An intelligent tracker auto-gains each frequency band, making sure the bass, mids, and treble *all* get their time to shine (no lazy zones allowed!).
4.  **Raw HID Injection**: We bypass high-overhead bloatware and send raw byte packets directly to the keyboard controller using Windows' `hid.dll`.

---

## 📂 Meet the Crew

*   `scan_hid.py` 🐕  
    **The Sniffer Dog.** Run this to scan all USB/motherboard HID endpoints. It filters out the noise and tells you if it can find your MSI keyboard controller.
*   `rgb_equalizer.py` 🎧  
    **The DJ.** Captures audio, does the heavy math, sets up the rolling peak tracking, and pushes raw RGB commands to your keys at a smooth 30 frames per second.
*   `requirements.txt` 📦  
    The shopping list of Python packages needed to run the show.

---

## 🚀 How to Start the Party

### 1. Install the Roadies (Dependencies)
First, make sure you have the required packages:
```bash
pip install -r requirements.txt
```
*(Note: `pyaudiowpatch` handles the Windows WASAPI loopback, and `numpy` does the heavy lifting math.)*

### 2. Sniff Out the Hardware
Find out if your keyboard is ready to dance:
```bash
python scan_hid.py
```

### 3. Test the Lights (The Probe)
Run a quick, diagnostic light show to make sure we can talk to the controller:
```bash
python rgb_equalizer.py --probe
```
*(Your keyboard should flash Red, Green, Blue, and then run a yellow wave from left to right. If nothing happens, make sure to run your terminal as **Administrator**!)*

### 4. Start the Disco!
Play some bangers on Spotify/YouTube/VLC and run:
```bash
python rgb_equalizer.py
```
Press `Ctrl+C` when your eyes are tired of the glorious disco.

---

## ⚠️ Side Effects & Warnings
*   May cause spontaneous headbanging.
*   Your friends might think you're hacking the mainframe when you're just listening to lo-fi beats.
*   Requires Windows (due to the WASAPI and direct `hid.dll` API usage).
