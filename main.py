from pathlib import Path
import random
import tkinter as tk
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageTk

# Window dimensions, standard artwork display size, and script directory path
WIDTH, HEIGHT = 860, 620
ART_SIZE = (420, 290)
BASE_DIR = Path(__file__).resolve().parent  # Folder where this .py file lives

# Six-color archaeological earth-tone palette with Pearl Aqua highlights + shadow tone
DARK_WALNUT = "#562A0E"
SHADOW_BROWN = "#3A1B07"
SADDLE_BROWN = "#78380C"
BURNT_CARAMEL = "#C8691C"
PAPAYA_WHIP = "#FFF0CC"
PALE_OAK = "#E0CFB6"
PEARL_AQUA = "#A4CBC6"

# Create the main application window and lock its size so canvas coordinates stay fixed
root = tk.Tk()
root.title("DigFolio — Interactive Archaeological Portfolio")
root.configure(bg=DARK_WALNUT)
root.resizable(False, False)

# Create the main drawing canvas occupying the space above the 96px bottom control dock
canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT - 96, bg=SADDLE_BROWN, highlightthickness=0)
canvas.pack(side="top")

# Track which screen is open ("map" or "spot"), which spot is active, and hover state
current_view = "map"
active_spot = None
hovered_spot_id = None

# Keeps references to active PhotoImage objects so Python's garbage
# collector does not delete images from memory while Tkinter displays them.
tk_refs = {}

# Stores integer canvas item IDs so existing images and progress bars
# can be updated in place with canvas.itemconfig() instead of redrawing everything.
art_item_id = None
dirt_item_id = None
progress_fill_id = None
progress_text_id = None


# AI-assisted: Draws a smooth rounded rectangle on a Tkinter canvas using a polygon
def draw_round_rect(target_canvas, x1, y1, x2, y2, r=14, **kwargs):
    # Clamp radius so it never exceeds half the box width or height
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    # Duplicate points along straight edges so smooth=True only curves the corners
    points = [
        x1 + r, y1,
        x1 + r, y1,
        x2 - r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1 + r,
        x1, y1,
    ]
    return target_canvas.create_polygon(points, smooth=True, **kwargs)


# AI-assisted: Custom pill-shaped canvas button replacing Tkinter's rectangular tk.Button
class RoundButton(tk.Canvas):
    # Draws a rounded button with hover state, drop shadow, and click callback

    def __init__(self, parent, text, width, height, bg_color, fg_color, hover_bg, command=None, font=("Georgia", 9, "bold")):
        # Initialize a small canvas slightly larger than the button to fit its drop shadow
        super().__init__(parent, width=width + 3, height=height + 3, bg=DARK_WALNUT, highlightthickness=0, cursor="hand2")
        self.text = text
        self.btn_w = width
        self.btn_h = height
        self.bg_color = bg_color
        self.fg_color = fg_color
        self.hover_bg = hover_bg
        self.command = command
        self.font = font
        self.hovering = False

        # Bind mouse enter, leave, and click events to trigger visual hover and callback
        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<Button-1>", self._on_click)
        self._redraw()

    def _set_hover(self, state):
        # Update hover flag and redraw button background color
        self.hovering = state
        self._redraw()

    def _on_click(self, _event):
        # Run the assigned callback function when clicked
        if self.command:
            self.command()

    def _redraw(self):
        # Clear and redraw the shadow, pill shape, and centered text label
        self.delete("all")
        fill_col = self.hover_bg if self.hovering else self.bg_color
        radius = self.btn_h // 2  # Half-height radius creates full pill-shaped ends
        draw_round_rect(self, 2, 2, self.btn_w + 2, self.btn_h + 2, r=radius, fill=SHADOW_BROWN, outline="")
        draw_round_rect(self, 0, 0, self.btn_w, self.btn_h, r=radius, fill=fill_col, outline="")
        self.create_text(
            self.btn_w // 2,
            self.btn_h // 2,
            text=self.text,
            fill=self.fg_color,
            font=self.font,
            justify="center",
        )


# AI-assisted: Custom round canvas slider replacing Tkinter's rectangular tk.Scale
class RoundSlider(tk.Canvas):
    # Draws a rounded pill track with a circular draggable thumb and live value readout

    def __init__(self, parent, from_val, to_val, length=185, command=None, center_zero=False):
        super().__init__(parent, width=length, height=34, bg=DARK_WALNUT, highlightthickness=0, cursor="hand2")
        self.from_val = from_val
        self.to_val = to_val
        self.length = length
        self.command = command
        self.center_zero = center_zero  # True fills active bar from 0 outward (for -/+ sliders)
        self.value = 0
        self.pad = 12       # Left/right padding so the circular knob doesn't clip at edges
        self.track_y = 22   # Vertical center line of the slider track
        self.thumb_r = 7    # Radius of the draggable circular knob
        self.hovering = False

        # Bind click, drag, and hover events so user can scrub or click anywhere on track
        self.bind("<Button-1>", self._on_drag)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self._redraw()

    def _set_hover(self, state):
        # Highlight knob color when cursor hovers over the slider
        self.hovering = state
        self._redraw()

    def get(self):
        # Return current integer value of the slider
        return self.value

    def set(self, val):
        # Clamp incoming value to [from_val, to_val], round to int, and redraw
        self.value = int(max(self.from_val, min(self.to_val, round(val))))
        self._redraw()

    def _val_to_x(self, val):
        # Convert a numeric slider value into an X pixel coordinate along the track
        span = self.to_val - self.from_val
        ratio = (val - self.from_val) / span if span else 0.0
        return self.pad + ratio * (self.length - 2 * self.pad)

    def _on_drag(self, event):
        # Convert mouse X position back into a numeric value and trigger callback
        usable_w = self.length - 2 * self.pad
        clamped_x = max(self.pad, min(self.length - self.pad, event.x))
        ratio = (clamped_x - self.pad) / usable_w
        new_val = int(round(self.from_val + ratio * (self.to_val - self.from_val)))
        if new_val != self.value:
            self.value = new_val
            self._redraw()
            if self.command:
                self.command(self.value)

    def _redraw(self):
        # Redraw value label, track, active highlight bar, and circular knob
        self.delete("all")
        x0, x1 = self.pad, self.length - self.pad
        ty = self.track_y
        tx = self._val_to_x(self.value)

        # Numeric readout centered above the thumb
        self.create_text(tx, 7, text=str(self.value), fill=PEARL_AQUA, font=("Courier", 8, "bold"))

        # Base rounded track (line with round endcaps)
        self.create_line(x0, ty, x1, ty, fill=SADDLE_BROWN, width=6, capstyle="round")

        # Active Pearl Aqua fill from center (0) or from left edge
        if self.center_zero and self.from_val < 0 < self.to_val:
            zx = self._val_to_x(0)
            self.create_line(zx, ty, tx, ty, fill=PEARL_AQUA, width=6, capstyle="round")
            self.create_oval(zx - 2, ty - 2, zx + 2, ty + 2, fill=PAPAYA_WHIP, outline="")
        else:
            self.create_line(x0, ty, tx, ty, fill=PEARL_AQUA, width=6, capstyle="round")

        # Circular knob thumb with subtle drop shadow
        r = self.thumb_r
        knob_fill = PEARL_AQUA if self.hovering else PAPAYA_WHIP
        self.create_oval(tx - r, ty - r + 1, tx + r, ty + r + 1, fill=SHADOW_BROWN, outline="")
        self.create_oval(tx - r, ty - r, tx + r, ty + r, fill=knob_fill, outline=DARK_WALNUT, width=2)


# Generates geometric fallback artwork if image files are not in assets/
def make_sample_art(w, h, seed):
    rng = np.random.default_rng(seed)
    y, x = np.ogrid[:h, :w]  # Create 2D row/column index grids for wave math
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    # Fill Red, Green, and Blue channels with smooth sine/cosine color gradients
    arr[:, :, 0] = np.clip(90 + 110 * np.sin(x / 35.0 + seed), 40, 235).astype(np.uint8)
    arr[:, :, 1] = np.clip(80 + 95 * np.cos(y / 28.0 + seed), 40, 220).astype(np.uint8)
    arr[:, :, 2] = np.clip(130 + 85 * np.sin((x + y) / 45.0), 60, 240).astype(np.uint8)

    img = Image.fromarray(arr, mode="RGB")
    draw = ImageDraw.Draw(img)
    # Draw 7 random colored rings on top so the fallback art has sharp edges to focus on
    for _ in range(7):
        cx, cy = rng.integers(50, w - 50), rng.integers(40, h - 40)
        r = rng.integers(18, 55)
        color = tuple(rng.integers(160, 255, size=3).tolist())
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=3)
    return img


# Creates a realistic soil overlay using Saddle Brown base colors, grain, and pebbles
def make_textured_dirt(w, h, seed=99):
    rng = np.random.default_rng(seed)
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[:, :] = [120, 56, 12]  # RGB values for Saddle Brown (#78380C)
    grain = rng.normal(0, 16, size=(h, w, 1))  # Add random brightness variation per pixel
    pebbles = (rng.random((h, w, 1)) > 0.965) * -38.0  # Darken ~3.5% of pixels to look like pebbles
    textured = np.clip(base + grain + pebbles, 35, 175).astype(np.uint8)
    return Image.fromarray(textured, mode="RGB")


# Searches assets/ for matching image files and crops/resizes them to ART_SIZE
def load_artwork(stem_name, fallback_seed=1):
    # Check common image extensions in order until a matching file is found
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        candidate = BASE_DIR / "assets" / f"{stem_name}{ext}"
        if candidate.exists():
            img = Image.open(candidate).convert("RGB")
            # ImageOps.fit crops and resizes cleanly without stretching aspect ratio
            return ImageOps.fit(img, ART_SIZE, method=Image.Resampling.LANCZOS)
    # Generate procedural art if no asset file exists yet
    return make_sample_art(ART_SIZE[0], ART_SIZE[1], fallback_seed)


# Helper that picks a random integer within [low, high] at least min_dist away from target
def random_offset_from(target, low, high, min_dist):
    choices = [v for v in range(low, high + 1) if abs(v - target) >= min_dist]
    return random.choice(choices)


# Pre-generate the soil texture once so it can be reused during brushing
DIRT_TEXTURE = make_textured_dirt(*ART_SIZE)

# Generate randomized optical targets and starting dial positions for Artwork 3
focus_target = random.randint(15, 85)
aperture_target = random.randint(15, 85)

# Data list storing each excavation pit's map box, mechanic, puzzle state, and project notes
spots = [
    {
        "id": "Artwork1",
        "sector": "SECTOR A-1",
        "title": "Stratigraphy Study I",
        "notes": "Mixed-media digital illustration.",
        "box": (105, 155, 265, 305),  # (x1, y1, x2, y2) clickable region on the map
        "mechanic": "scrape",
        "unlocked": False,
        "progress": 0.0,
        "dirt_mask": Image.new("L", ART_SIZE, 255),  # 8-bit alpha mask (255 = solid opaque dirt)
    },
    {
        "id": "Artwork2",
        "sector": "SECTOR B-2",
        "title": "Chromatic Relic II",
        "notes": "Eye Color study.",
        "box": (350, 245, 510, 395),
        "mechanic": "rgb",
        "unlocked": False,
        "progress": 0.0,
        "rx": random_offset_from(0, -38, 38, 12),    # Random horizontal Red offset (>=12px off 0)
        "by": random_offset_from(0, -38, 38, 12),    # Random vertical Blue offset (>=12px off 0)
        "wave": random_offset_from(0, -24, 24, 8),   # Random Green wave distortion (>=8 off 0)
    },
    {
        "id": "Artwork3",
        "sector": "SECTOR C-3",
        "title": "Subsurface Vessel III",
        "notes": "Architectural concept piece.",
        "box": (595, 145, 755, 295),
        "mechanic": "focus",
        "unlocked": False,
        "progress": 0.0,
        "focus": random_offset_from(focus_target, 0, 100, 25),          # Random start >=25 away from target
        "target_focus": focus_target,                                  # Randomized focus sweet spot
        "aperture": random_offset_from(aperture_target, 0, 100, 25),    # Random start >=25 away from target
        "target_aperture": aperture_target,                            # Randomized aperture sweet spot
    },
]

# Load all artworks into memory at startup
spot_art = {}
# AI-assisted: Pre-caches 19 Gaussian blur levels (0=sharp .. 18=blurry) per artwork
# at startup so dragging the Focus slider updates smoothly without real-time filter lag.
spot_blur_levels = {}

for idx, s in enumerate(spots, start=1):
    art = load_artwork(s["id"], idx * 17)
    spot_art[s["id"]] = art
    spot_blur_levels[s["id"]] = [art] + [
        art.filter(ImageFilter.GaussianBlur(radius=r * 1.15)) for r in range(1, 19)
    ]

# Bottom 96px control bar separated from the canvas by a subtle top border
control_bar = tk.Frame(root, bg=DARK_WALNUT, height=96, highlightbackground=BURNT_CARAMEL, highlightthickness=1)
control_bar.pack(fill="x", side="bottom")
control_bar.pack_propagate(False)  # Keeps the bar fixed at 96px tall

# Left container inside control_bar for the rounded "Back to Map" button
left_dock = tk.Frame(control_bar, bg=DARK_WALNUT)
left_dock.pack(side="left", padx=14, fill="y")

back_btn = RoundButton(
    left_dock,
    text="← DIGSITE MAP",
    width=142,
    height=34,
    bg_color=PEARL_AQUA,
    fg_color=DARK_WALNUT,
    hover_bg=PAPAYA_WHIP,
    font=("Georgia", 9, "bold"),
    command=lambda: show_map(),
)

# Instructional text shown on the map screen and during dirt scraping
hint_label = tk.Label(
    control_bar,
    text="Click any excavation grid on the map to inspect & restore the artifact.",
    bg=DARK_WALNUT,
    fg=PALE_OAK,
    font=("Georgia", 10, "italic"),
)
hint_label.pack(side="left", padx=16)

# Container frame and slider dictionary for the 3 RGB calibration sliders
rgb_panel = tk.Frame(control_bar, bg=DARK_WALNUT)
rgb_sliders = {}


# AI-assisted: Factory helper that builds a labeled round slider paired with -1/+1 nudge buttons
def make_rgb_control(parent, label_txt, key, from_val, to_val):
    col = tk.Frame(parent, bg=DARK_WALNUT)
    col.pack(side="left", padx=8)

    # Top row holds the channel name on the left and fine-tune buttons on the right
    top_row = tk.Frame(col, bg=DARK_WALNUT)
    top_row.pack(fill="x")

    tk.Label(top_row, text=label_txt, bg=DARK_WALNUT, fg=PAPAYA_WHIP, font=("Courier", 8, "bold")).pack(side="left")

    slider = RoundSlider(
        col,
        from_val=from_val,
        to_val=to_val,
        length=185,
        center_zero=True,
        command=lambda _v: on_rgb_change(),
    )
    rgb_sliders[key] = slider

    # Steps the slider value by +1 or -1 within allowed min/max bounds
    def nudge(delta):
        if not active_spot or active_spot["unlocked"]:
            return
        slider.set(slider.get() + delta)
        on_rgb_change()

    tk.Button(
        top_row, text="▶", bg=SADDLE_BROWN, fg=PAPAYA_WHIP, bd=0, padx=5, font=("Arial", 7), cursor="hand2", command=lambda: nudge(1)
    ).pack(side="right", padx=1)
    tk.Button(
        top_row, text="◀", bg=SADDLE_BROWN, fg=PAPAYA_WHIP, bd=0, padx=5, font=("Arial", 7), cursor="hand2", command=lambda: nudge(-1)
    ).pack(side="right", padx=1)

    slider.pack(pady=(2, 0))


# Build the three independent RGB/wave calibration controls
make_rgb_control(rgb_panel, "RED X-SHIFT", "rx", -40, 40)
make_rgb_control(rgb_panel, "BLUE Y-SHIFT", "by", -40, 40)
make_rgb_control(rgb_panel, "GREEN SHEAR", "wave", -25, 25)

# Container frame and slider dictionary for the dual-dial optical puzzle
focus_panel = tk.Frame(control_bar, bg=DARK_WALNUT)
focus_sliders = {}


# AI-assisted: Factory helper that builds a 0-100 round optical dial paired with -1/+1 nudge buttons
def make_focus_control(parent, label_txt, key):
    col = tk.Frame(parent, bg=DARK_WALNUT)
    col.pack(side="left", padx=10)

    # Top row holds the optical parameter label and -1/+1 step buttons
    top_row = tk.Frame(col, bg=DARK_WALNUT)
    top_row.pack(fill="x")

    tk.Label(top_row, text=label_txt, bg=DARK_WALNUT, fg=PAPAYA_WHIP, font=("Courier", 8, "bold")).pack(side="left")

    slider = RoundSlider(
        col,
        from_val=0,
        to_val=100,
        length=215,
        center_zero=False,
        command=lambda _v: on_focus_change(),
    )
    focus_sliders[key] = slider

    # Steps the optical dial by +1 or -1 between 0 and 100
    def nudge(delta):
        if not active_spot or active_spot["unlocked"] or active_spot["mechanic"] != "focus":
            return
        slider.set(slider.get() + delta)
        on_focus_change()

    tk.Button(
        top_row, text="▶", bg=SADDLE_BROWN, fg=PAPAYA_WHIP, bd=0, padx=5, font=("Arial", 7), cursor="hand2", command=lambda: nudge(1)
    ).pack(side="right", padx=1)
    tk.Button(
        top_row, text="◀", bg=SADDLE_BROWN, fg=PAPAYA_WHIP, bd=0, padx=5, font=("Arial", 7), cursor="hand2", command=lambda: nudge(-1)
    ).pack(side="right", padx=1)

    slider.pack(pady=(2, 0))


# Build the Focal Depth and Aperture/Chroma sliders
make_focus_control(focus_panel, "FOCAL DEPTH (0–100mm)", "focus")
make_focus_control(focus_panel, "APERTURE / CHROMA", "aperture")

# Rounded manual shutter capture button so the user must judge sharpness visually to unlock
capture_btn = RoundButton(
    focus_panel,
    text="CAPTURE\nSHUTTER",
    width=104,
    height=42,
    bg_color=BURNT_CARAMEL,
    fg_color=PAPAYA_WHIP,
    hover_bg=PEARL_AQUA,
    font=("Georgia", 8, "bold"),
    command=lambda: attempt_focus_capture(),
)
capture_btn.pack(side="left", padx=(12, 4), pady=8)


# Switches back to the top-down digsite map and hides workbench controls
def show_map():
    global current_view, active_spot
    current_view = "map"
    active_spot = None
    # Hide workbench buttons and slider panels
    back_btn.pack_forget()
    rgb_panel.pack_forget()
    focus_panel.pack_forget()
    # Restore default map instruction text
    hint_label.config(text="Click any excavation grid on the map to inspect & restore the artifact.")
    hint_label.pack(side="left", padx=16)
    draw_map()


# Draws a decorative archaeological compass rose in the bottom-left corner of the map
def draw_compass_rose(cx, cy, r=24):
    # Outer dashed ring and crosshairs
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=PALE_OAK, width=1, dash=(3, 2))
    canvas.create_line(cx, cy - r - 5, cx, cy + r + 5, fill=PALE_OAK, width=1)
    canvas.create_line(cx - r - 5, cy, cx + r + 5, cy, fill=PALE_OAK, width=1)
    # Pearl Aqua North pointer triangle and "N" label
    canvas.create_polygon(cx, cy - r - 4, cx - 4, cy, cx + 4, cy, fill=PEARL_AQUA, outline="")
    canvas.create_text(cx, cy - r - 12, text="N", fill=PEARL_AQUA, font=("Courier", 8, "bold"))


# Renders the digsite coordinate grid, header plaque, expedition path, and rounded excavation pits
def draw_map():
    tk_refs.clear()
    canvas.delete("all")
    map_h = HEIGHT - 96

    # Fill background and draw 40px survey grid lines with Easting markers (2E, 4E, etc.)
    canvas.create_rectangle(0, 0, WIDTH, map_h, fill=SADDLE_BROWN, outline="")
    for x in range(0, WIDTH, 40):
        canvas.create_line(x, 0, x, map_h, fill=DARK_WALNUT)
        if x % 80 == 0 and x > 0:
            canvas.create_text(x, 82, text=f"{x//40}E", fill=PALE_OAK, font=("Courier", 8))
    for y in range(0, map_h, 40):
        canvas.create_line(0, y, WIDTH, y, fill=DARK_WALNUT)

    # Dashed expedition survey path linking Sector A-1 -> Sector B-2 -> Sector C-3
    centers = [((s["box"][0] + s["box"][2]) // 2, (s["box"][1] + s["box"][3]) // 2) for s in spots]
    for i in range(len(centers) - 1):
        canvas.create_line(
            centers[i][0], centers[i][1], centers[i + 1][0], centers[i + 1][1],
            fill=PALE_OAK, width=2, dash=(6, 4)
        )

    draw_compass_rose(62, map_h - 54)

    # Rounded top title banner with drop shadow and restored artifact counter
    draw_round_rect(canvas, 29, 21, WIDTH - 19, 73, r=18, fill=SHADOW_BROWN, outline="")
    draw_round_rect(canvas, 24, 16, WIDTH - 24, 68, r=18, fill=PAPAYA_WHIP, outline=DARK_WALNUT, width=3)
    draw_round_rect(canvas, 29, 21, WIDTH - 29, 63, r=14, fill="", outline=BURNT_CARAMEL, width=1)
    canvas.create_text(
        46, 42, anchor="w", text="DIGFOLIO  //  EXCAVATION SITE 01", fill=DARK_WALNUT, font=("Georgia", 13, "bold")
    )
    unlocked_count = sum(1 for s in spots if s["unlocked"])
    canvas.create_text(
        WIDTH - 46,
        42,
        anchor="e",
        text=f"RESTORED: {unlocked_count} / {len(spots)}",
        fill=SADDLE_BROWN,
        font=("Courier", 11, "bold"),
    )

    # Loop through each excavation pit and draw its rounded shadow, frame, stakes, and preview
    for spot in spots:
        x1, y1, x2, y2 = spot["box"]
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        is_hover = spot["id"] == hovered_spot_id
        border_col = PEARL_AQUA if (spot["unlocked"] or is_hover) else PALE_OAK
        pit_fill = PEARL_AQUA if spot["unlocked"] else BURNT_CARAMEL

        # Rounded drop shadow + outer trench border + inner excavation pit
        draw_round_rect(canvas, x1 - 5, y1 - 5, x2 + 15, y2 + 15, r=22, fill=SHADOW_BROWN, outline="")
        draw_round_rect(canvas, x1 - 10, y1 - 10, x2 + 10, y2 + 10, r=22, fill=DARK_WALNUT, outline=border_col, width=3)
        draw_round_rect(canvas, x1, y1, x2, y2, r=16, fill=pit_fill, outline=PAPAYA_WHIP, width=2)

        # Four corner survey stakes inset slightly to follow the rounded corners
        for sx, sy in [(x1 + 5, y1 + 5), (x2 - 5, y1 + 5), (x1 + 5, y2 - 5), (x2 - 5, y2 - 5)]:
            canvas.create_oval(sx - 3, sy - 3, sx + 3, sy + 3, fill=PAPAYA_WHIP, outline=DARK_WALNUT)

        canvas.create_text(cx, y1 + 18, text=spot["sector"], fill=DARK_WALNUT, font=("Courier", 9, "bold"))

        # Show restored miniature artwork thumbnail inside unlocked pits; otherwise show title
        if spot["unlocked"]:
            thumb = spot_art[spot["id"]].resize((112, 74), Image.Resampling.LANCZOS)
            tk_thumb = ImageTk.PhotoImage(thumb)
            tk_refs[f"thumb_{spot['id']}"] = tk_thumb
            draw_round_rect(canvas, cx - 60, cy - 39, cx + 60, cy + 39, r=10, fill=DARK_WALNUT, outline=DARK_WALNUT, width=2)
            canvas.create_image(cx, cy, image=tk_thumb)
            badge_text = "★ UNLOCKED"
        else:
            canvas.create_text(
                cx, cy, text=spot["title"], fill=PAPAYA_WHIP, font=("Georgia", 11, "bold"), width=140, justify="center"
            )
            badge_text = "UNCALIBRATED" if spot["mechanic"] == "focus" else f"BURIED ({int(spot['progress'] * 100)}%)"

        canvas.create_text(cx, y2 - 16, text=badge_text, fill=DARK_WALNUT, font=("Courier", 9, "bold"))


# Opens the restoration workbench for a clicked excavation spot and packs its controls
def open_spot(spot):
    global current_view, active_spot
    current_view = "spot"
    active_spot = spot

    # Hide any controls from a previous view and show the Back button
    hint_label.pack_forget()
    rgb_panel.pack_forget()
    focus_panel.pack_forget()
    back_btn.pack(pady=28)

    # Show the appropriate bottom control panel for the active puzzle mechanic
    if spot["mechanic"] == "rgb" and not spot["unlocked"]:
        # Sync RGB sliders with the spot's current channel offsets
        rgb_sliders["rx"].set(spot["rx"])
        rgb_sliders["by"].set(spot["by"])
        rgb_sliders["wave"].set(spot["wave"])
        rgb_panel.pack(side="right", padx=14, pady=12)
    elif spot["mechanic"] == "focus" and not spot["unlocked"]:
        # Sync Focus and Aperture dials with the spot's current optical settings
        focus_sliders["focus"].set(spot["focus"])
        focus_sliders["aperture"].set(spot["aperture"])
        focus_panel.pack(side="right", padx=16, pady=12)
    else:
        # Show text instructions for dirt scraping or archived confirmation
        msg = (
            "Artifact restored and archived."
            if spot["unlocked"]
            else "Drag your brush across the soil to excavate the artifact."
        )
        hint_label.config(text=msg)
        hint_label.pack(side="left", padx=16)

    build_spot_scene()


# Updates the Pearl Aqua progress bar width and percentage text in place
def update_progress_ui():
    if not active_spot or progress_fill_id is None:
        return
    pct = 1.0 if active_spot["unlocked"] else min(1.0, active_spot["progress"])
    bar_x1, bar_y1, bar_x2, bar_y2 = 220, 412, WIDTH - 220, 430
    fill_w = bar_x1 + int((bar_x2 - bar_x1) * pct)
    # Updates bar coordinates and label in place without redrawing the canvas
    canvas.coords(progress_fill_id, bar_x1, bar_y1, fill_w, bar_y2)
    canvas.itemconfig(progress_text_id, text=f"RESTORATION PROGRESS: {int(pct * 100)}%")


# Evaluates completion rules for dirt scraping (>=92%) and RGB alignment (<=1px)
def check_unlock(spot):
    if spot["unlocked"]:
        return

    if spot["mechanic"] == "scrape":
        mask_arr = np.asarray(spot["dirt_mask"])
        # Ratio of transparent (0) pixels to total pixels in the dirt mask
        cleared_ratio = np.count_nonzero(mask_arr == 0) / mask_arr.size
        spot["progress"] = min(1.0, cleared_ratio / 0.92)
        if cleared_ratio >= 0.92:
            spot["unlocked"] = True
            spot["progress"] = 1.0
            open_spot(spot)  # Refresh workbench to reveal unlocked project notes

    elif spot["mechanic"] == "rgb":
        # Normalized average error across all three RGB/wave sliders
        err = abs(spot["rx"]) / 40.0 + abs(spot["by"]) / 40.0 + abs(spot["wave"]) / 25.0
        spot["progress"] = max(0.0, 1.0 - (err / 3.0))
        if abs(spot["rx"]) <= 1 and abs(spot["by"]) <= 1 and abs(spot["wave"]) <= 1:
            # Snap channels to exact 0 offset and unlock the artwork
            spot["rx"], spot["by"], spot["wave"] = 0, 0, 0
            spot["unlocked"] = True
            spot["progress"] = 1.0
            open_spot(spot)

    update_progress_ui()


# Checks if Focus and Aperture dials are within +/-2 of their hidden targets when clicked
def attempt_focus_capture():
    if not active_spot or active_spot["mechanic"] != "focus" or active_spot["unlocked"]:
        return
    # Calculate distance from each dial's hidden target sweet spot
    focus_err = abs(active_spot["focus"] - active_spot["target_focus"])
    ap_err = abs(active_spot["aperture"] - active_spot["target_aperture"])

    if focus_err <= 2 and ap_err <= 2:
        # Snap both dials to exact target values and unlock the artwork
        active_spot["focus"] = active_spot["target_focus"]
        active_spot["aperture"] = active_spot["target_aperture"]
        active_spot["unlocked"] = True
        active_spot["progress"] = 1.0
        open_spot(active_spot)
    elif progress_text_id is not None:
        # Reject shutter press if either dial is outside the +/-2 tolerance
        canvas.itemconfig(
            progress_text_id,
            text="SHUTTER REJECTED: OPTICS STILL OUT OF CALIBRATION",
            fill=PALE_OAK,
        )


# Applies horizontal Red shift, vertical Blue shift, and Green sine-wave shear
def get_multi_rgb_image(spot):
    base = np.asarray(spot_art[spot["id"]])
    rx, by, wave = spot["rx"], spot["by"], spot["wave"]
    # Return clean original image if already unlocked or all offsets are 0
    if (rx == 0 and by == 0 and wave == 0) or spot["unlocked"]:
        return spot_art[spot["id"]]

    h, _w, _ = base.shape
    out = base.copy()
    out[:, :, 0] = np.roll(base[:, :, 0], rx, axis=1)  # Shift Red channel left/right
    out[:, :, 2] = np.roll(base[:, :, 2], by, axis=0)  # Shift Blue channel up/down

    # Shift each row of the Green channel using a sine wave
    if wave != 0:
        y_idx = np.arange(h)
        row_shifts = (wave * np.sin(y_idx / 11.0)).astype(int)
        for y in range(h):
            out[y, :, 1] = np.roll(base[y, :, 1], row_shifts[y])

    return Image.fromarray(out, mode="RGB")


# Selects pre-cached blur level from focus error, then applies aperture washout & fringe
def get_focused_image(spot):
    if spot["unlocked"]:
        return spot_art[spot["id"]]

    focus_err = abs(spot["focus"] - spot["target_focus"])
    ap_err = abs(spot["aperture"] - spot["target_aperture"])

    # Pick pre-cached blurred image corresponding to distance from target focus
    blur_idx = min(18, int(focus_err / 2.2))
    img = spot_blur_levels[spot["id"]][blur_idx]

    # When aperture is off-target, brighten pixels (washout) and split Red/Blue edges (fringing)
    if ap_err > 0:
        arr = np.asarray(img, dtype=np.int16)
        fringe = int(ap_err / 5)
        washout = int(ap_err * 0.9)
        out = np.clip(arr + washout, 0, 255).astype(np.uint8)
        out[:, :, 0] = np.roll(out[:, :, 0], fringe, axis=1)
        out[:, :, 2] = np.roll(out[:, :, 2], -fringe, axis=1)
        return Image.fromarray(out, mode="RGB")

    return img


# Draws the workbench frame, centered artwork, active dirt/distortion, and rounded notes/status cards
def build_spot_scene():
    global art_item_id, dirt_item_id, progress_fill_id, progress_text_id
    if not active_spot:
        return

    # Clear canvas and reset cached item IDs before building the workbench scene
    tk_refs.clear()
    canvas.delete("all")
    dirt_item_id = None
    progress_fill_id = None
    progress_text_id = None
    view_h = HEIGHT - 96

    spot = active_spot
    art_w, art_h = ART_SIZE
    ox, oy = (WIDTH - art_w) // 2, 76  # Top-left coordinates for centered artwork with bottom margin

    # Draw dark backdrop with subtle grid texture and rounded wooden specimen frame
    canvas.create_rectangle(0, 0, WIDTH, view_h, fill=DARK_WALNUT, outline="")
    for gx in range(0, WIDTH, 48):
        canvas.create_line(gx, 0, gx, view_h, fill=SHADOW_BROWN)
    for gy in range(0, view_h, 48):
        canvas.create_line(0, gy, WIDTH, gy, fill=SHADOW_BROWN)

    frame_outline = PEARL_AQUA if spot["unlocked"] else PALE_OAK
    draw_round_rect(canvas, ox - 7, oy - 7, ox + art_w + 17, oy + art_h + 17, r=18, fill=SHADOW_BROWN, outline="")
    draw_round_rect(canvas, ox - 12, oy - 12, ox + art_w + 12, oy + art_h + 12, r=18, fill=SADDLE_BROWN, outline=frame_outline, width=3)

    # Rounded top header banner showing sector and artwork title
    banner_fill = PEARL_AQUA if spot["unlocked"] else PAPAYA_WHIP
    header_txt = f"{spot['sector']}   |   {spot['title'].upper()}"
    draw_round_rect(canvas, 45, 17, WIDTH - 35, 59, r=16, fill=SHADOW_BROWN, outline="")
    draw_round_rect(canvas, 40, 12, WIDTH - 40, 54, r=16, fill=banner_fill, outline=BURNT_CARAMEL, width=2)
    canvas.create_text(WIDTH // 2, 33, text=header_txt, fill=DARK_WALNUT, font=("Georgia", 12, "bold"))

    # Choose the starting image based on whether the piece is locked or unlocked
    if spot["unlocked"]:
        initial_img = spot_art[spot["id"]]
    elif spot["mechanic"] == "rgb":
        initial_img = get_multi_rgb_image(spot)
    elif spot["mechanic"] == "focus":
        initial_img = get_focused_image(spot)
    else:
        initial_img = spot_art[spot["id"]]

    # Display the artwork image on the canvas and save its reference and item ID
    tk_art = ImageTk.PhotoImage(initial_img)
    tk_refs["art"] = tk_art
    art_item_id = canvas.create_image(ox, oy, anchor="nw", image=tk_art)

    # For scrape puzzles, layer the textured dirt image with its alpha mask on top
    if not spot["unlocked"] and spot["mechanic"] == "scrape":
        dirt_rgba = DIRT_TEXTURE.copy()
        dirt_rgba.putalpha(spot["dirt_mask"])
        tk_dirt = ImageTk.PhotoImage(dirt_rgba)
        tk_refs["dirt"] = tk_dirt
        dirt_item_id = canvas.create_image(ox, oy, anchor="nw", image=tk_dirt)

    # Below the frame (with breathing room): show rounded notes plaque OR progress/status bar
    if spot["unlocked"]:
        draw_round_rect(canvas, 100, 405, WIDTH - 90, 509, r=20, fill=SHADOW_BROWN, outline="")
        draw_round_rect(canvas, 95, 400, WIDTH - 95, 504, r=20, fill=PAPAYA_WHIP, outline=PEARL_AQUA, width=3)
        draw_round_rect(canvas, 101, 406, WIDTH - 101, 498, r=15, fill="", outline=BURNT_CARAMEL, width=1)
        canvas.create_text(
            WIDTH // 2, 428, text=f"★  ARTIFACT RESTORED — {spot['title'].upper()}  ★", fill=DARK_WALNUT, font=("Georgia", 11, "bold")
        )
        canvas.create_text(
            WIDTH // 2, 466, text=spot["notes"], fill=SADDLE_BROWN, font=("Georgia", 10, "italic"), width=600, justify="center"
        )
    elif spot["mechanic"] == "focus":
        # Optical puzzle hides the percentage bar so user relies on visual sharpness
        progress_text_id = canvas.create_text(
            WIDTH // 2,
            432,
            text="OPTICAL STATUS: UNCALIBRATED — ALIGN BOTH DIALS & PRESS CAPTURE",
            fill=PALE_OAK,
            font=("Courier", 10, "bold"),
        )
    else:
        # Draw progress bar container and dynamic Pearl Aqua fill bar
        bar_x1, bar_y1, bar_x2, bar_y2 = 220, 412, WIDTH - 220, 430
        draw_round_rect(canvas, bar_x1 - 3, bar_y1 - 3, bar_x2 + 3, bar_y2 + 3, r=10, fill=SHADOW_BROWN, outline=PEARL_AQUA, width=1)
        draw_round_rect(canvas, bar_x1, bar_y1, bar_x2, bar_y2, r=8, fill=SADDLE_BROWN, outline=PALE_OAK, width=1)
        progress_fill_id = canvas.create_rectangle(bar_x1, bar_y1, bar_x1, bar_y2, fill=PEARL_AQUA, outline="")
        progress_text_id = canvas.create_text(
            WIDTH // 2, 450, text="RESTORATION PROGRESS: 0%", fill=PAPAYA_WHIP, font=("Courier", 10, "bold")
        )
        update_progress_ui()


# Reads all 3 RGB sliders, checks unlock status, and updates the canvas image in place
def on_rgb_change():
    if not active_spot or active_spot["mechanic"] != "rgb" or active_spot["unlocked"]:
        return
    # Store updated slider values in the active spot dictionary
    active_spot["rx"] = rgb_sliders["rx"].get()
    active_spot["by"] = rgb_sliders["by"].get()
    active_spot["wave"] = rgb_sliders["wave"].get()
    check_unlock(active_spot)
    # Re-render distorted preview if the puzzle isn't unlocked yet
    if not active_spot["unlocked"]:
        tk_art = ImageTk.PhotoImage(get_multi_rgb_image(active_spot))
        tk_refs["art"] = tk_art
        canvas.itemconfig(art_item_id, image=tk_art)

# Reads Focus and Aperture dials and updates the blurred/fringed image in place
def on_focus_change():
    if not active_spot or active_spot["mechanic"] != "focus" or active_spot["unlocked"]:
        return
    # Store updated dial positions and reset any previous shutter rejection message
    active_spot["focus"] = focus_sliders["focus"].get()
    active_spot["aperture"] = focus_sliders["aperture"].get()
    if progress_text_id is not None:
        canvas.itemconfig(
            progress_text_id,
            text="OPTICAL STATUS: UNCALIBRATED — ALIGN BOTH DIALS & PRESS CAPTURE",
            fill=PALE_OAK,
        )
    tk_art = ImageTk.PhotoImage(get_focused_image(active_spot))
    tk_refs["art"] = tk_art
    canvas.itemconfig(art_item_id, image=tk_art)  # In-place image swap


# Handles left-clicks: opens excavation spots on the map or begins scraping in a spot
def handle_click(event):
    if current_view == "map":
        # Check if click coordinates fall inside any excavation pit's bounding box
        for spot in spots:
            x1, y1, x2, y2 = spot["box"]
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                open_spot(spot)
                return
    elif current_view == "spot":
        # Trigger initial brush dab on single click inside an active scrape puzzle
        handle_drag(event)


# Erases circular holes in the dirt alpha mask while holding left-click and dragging
def handle_drag(event):
    if current_view != "spot" or not active_spot or active_spot["unlocked"]:
        return
    if active_spot["mechanic"] == "scrape":
        art_w, art_h = ART_SIZE
        ox, oy = (WIDTH - art_w) // 2, 76
        lx, ly = event.x - ox, event.y - oy  # Convert canvas coords into local artwork coords
        if -30 <= lx <= art_w + 30 and -30 <= ly <= art_h + 30:
            r = 28  # Brush radius in pixels
            draw = ImageDraw.Draw(active_spot["dirt_mask"])
            draw.ellipse((lx - r, ly - r, lx + r, ly + r), fill=0)  # Paint 0 (transparent) onto mask

            # Re-apply updated mask to the soil texture and swap it onto the canvas
            dirt_rgba = DIRT_TEXTURE.copy()
            dirt_rgba.putalpha(active_spot["dirt_mask"])
            tk_dirt = ImageTk.PhotoImage(dirt_rgba)
            tk_refs["dirt"] = tk_dirt
            canvas.itemconfig(dirt_item_id, image=tk_dirt)  #In-place image swap
            check_unlock(active_spot)


# Highlights excavation pit borders and changes cursor to a hand pointer on hover
def handle_motion(event):
    global hovered_spot_id
    if current_view == "map":
        new_hover = None
        # Check whether the mouse cursor is currently over any excavation pit
        for spot in spots:
            x1, y1, x2, y2 = spot["box"]
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                new_hover = spot["id"]
                break
        # Only redraw the map when the hovered spot actually changes
        if new_hover != hovered_spot_id:
            hovered_spot_id = new_hover
            canvas.config(cursor="hand2" if new_hover else "")
            draw_map()


# Bind mouse click, drag, and motion events to the canvas and start the GUI loop
canvas.bind("<Button-1>", handle_click)
canvas.bind("<B1-Motion>", handle_drag)
canvas.bind("<Motion>", handle_motion)

show_map()
root.mainloop()