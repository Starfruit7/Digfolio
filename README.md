# Digfolio

An interactive, gamified portfolio space where artwork is hidden behind restoration puzzles that the viewer must actively solve to uncover each piece and view its project notes.

<img src="demo/Digsite_Map.png" alt="Digsite Map" width="500" /> <img src="demo/Scrape_Puzzle.gif" alt="Dirt Scraping Demo" width="500" />
<img src="demo/RGB_Calibration.gif" alt="RGB Calibration Demo" width="500" /> <img src="demo/Camera_Refocusing.gif" alt="Camera Refocusing Demo" width="500" />

## Theme & Visuals

The theme is an archaeological digsite, featuring a background grid with frames and text layered in front.

The palette uses warm earth tones (browns, ochre, terracotta) and deep browns for the surrounding site, paired with cool blues for contrast and UI highlights:
* **Dark Walnut:** `#562A0E`
* **Saddle Brown:** `#78380C`
* **Burnt Caramel:** `#C8691C`
* **Papaya Whip:** `#FFF0CC`
* **Pale Oak:** `#E0CFB6`
* **Pearl Aqua:** `#A4CBC6`

## How to Play & Restoration Mechanics

Click any excavation pit on the top-down digsite map (`SECTOR A-1`, `SECTOR B-2`, `SECTOR C-3`) to open its restoration workbench and unlock the artwork and project notes:

1. **Textured Dirt Scraping (`SECTOR A-1`):**
   * Click and drag across the procedurally textured soil layer using the circular brush to erase sediment and reveal the artwork underneath.
   * Clearing at least **92%** of the dirt automatically snaps the remaining layer away and unlocks the piece.
2. **Multi-Control RGB & Wave Calibration (`SECTOR B-2`):**
   * Adjust three independent controls—**Red X-Shift**, **Blue Y-Shift**, and **Green Shear**—along with the `◀` / `▶` fine-tune nudge buttons.
   * Align all channels within `±1` of `0` offset to snap the colors back together and unlock the piece.
3. **Camera Refocusing Lens (`SECTOR C-3`):**
   * Adjust two coupled dials—**Focal Depth (0–100mm)** (controlling blur) and **Aperture / Chroma** (controlling exposure washout and color fringing)—along with their `◀` / `▶` fine-tune buttons.
   * Judge sharpness visually without a progress bar, then click **CAPTURE SHUTTER** when both dials are calibrated within `±2` of their hidden targets to unlock the piece.

## Tech Stack

* **Tkinter (`tkinter`):** 2D desktop GUI window, interactive `tk.Canvas` digsite map, mouse click/drag/hover events, sliders, and nudge/shutter buttons.
* **Pillow (`PIL`):** Loading and fitting artwork assets (`ImageOps`), drawing circular eraser masks (`ImageDraw`), pre-caching Gaussian blur levels (`ImageFilter`), and bridging images to Tkinter (`ImageTk`).
* **NumPy (`numpy`):** Vectorized pixel-array manipulation for procedural dirt textures, RGB channel shifting (`np.roll`), sine-wave row shear, exposure washout (`np.clip`), and cleared-pixel calculations.

## Getting Started & Setup

### 1. Project Folder Structure
Organize your project directory like this before running the app:

```text
digfolio/
├── digfolio.py
├── README.md
└── assets/
    ├── Artwork1.png   # (or .jpg, .jpeg, .webp)
    ├── Artwork2.png
    └── Artwork3.png
```

### 2. **Install dependencies:**
Make sure Python 3 is installed, then install Pillow and NumPy:

   ```bash
   pip install pillow numpy
```
