# Fault-Tolerant Parallel Map Generator

A robust, multi-threaded terrain generation tool featuring a **Self-Healing Pipeline Architecture**.

##  Project Overview
This application demonstrates advanced parallel programming concepts by simulating a noisy data environment. It generates procedural terrain maps while simultaneously detecting and repairing corrupted data caused by simulated thread calculation errors.

### Key Features (Why this is cool):
* **Pipeline Architecture:** Separation of concerns between **Producers** (Terrain Generators) and the **Consumer** (Validator/Writer).
* **Fault Tolerance:** The system actively simulates "glitches" (random data corruption in worker threads) and uses a **Sanitization Layer** to detect and repair these errors in real-time.
* **Visual Feedback:** "Repaired" pixels are marked with a specific color (Magenta) in the final output to visually demonstrate where the system intervened.
* **Performance:** Uses `queue.Queue` for non-blocking communication and efficient load balancing between 4+ worker threads.

## 🛠 Architecture & Logic

### 1. The Generators (Producers)
* **Role:** Calculate height maps using math functions (Sin/Cos noise).
* **Simulation:** To mimic real-world instability (e.g., sensor noise or transmission errors), these threads have a 5% chance to inject **invalid data** (impossible colors) into a chunk.

### 2. The Validator (Consumer & Healer)
* **Role:** Acts as a firewall between raw calculations and the final memory storage.
* **Sanitization Logic:**
    1.  Receives a data chunk.
    2.  Scans for integrity violations (e.g., RGB values < 0 or > 255).
    3.  **Repairs** invalid pixels by replacing them with a fallback safe value (Magenta marker).
    4.  Writes only validated/sanitized data to the shared `MapData` structure.
* **Reporting:** Tracks statistics on how many glitches were caught and fixed.

## How to Run

### Prerequisites
* Python 3.x (No external libraries required)

### Execution
Run the script from the terminal:
```bash
python map_generator.py
```
### Outputs
1.  terrain_map.ppm: The final visual map. Open with GIMP, IrfanView, or VLC. Look for Magenta dots – these are the errors the system saved you from!

2.  run_report.txt: A log file summarizing the job (e.g., "Total Pixels Repaired: 142")


Alexandre Basseville

23.11.2025


