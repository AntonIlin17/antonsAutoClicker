"""
Anton's Autoclicker - A gaming autoclicker with hotkey support
Press F9 to start/stop clicking at the current mouse position
"""

import tkinter as tk
from tkinter import ttk
import threading
import time
from pynput.mouse import Button, Controller as MouseController
from pynput.keyboard import Key, Listener as KeyboardListener

class Autoclicker:
    def __init__(self):
        self.clicking = False
        self.mouse = MouseController()
        self.click_thread = None
        self.position_thread = None
        self.show_position = False
        self.keyboard_listener = None
        self.cached_interval = 0.1  # Cached interval in seconds
        
        # Create the main window
        self.root = tk.Tk()
        self.root.title("Anton's Autoclicker")
        self.root.geometry("320x320")
        self.root.resizable(False, False)
        self.root.configure(bg="white")
        
        # Set window to stay on top (useful for gaming)
        self.root.attributes("-topmost", True)
        
        self.setup_styles()
        self.create_widgets()
        self.start_keyboard_listener()
        
        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        
    def setup_styles(self):
        """Configure custom styles for a clean black and white theme"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Black and white colors only
        bg_white = "white"
        bg_gray = "#f0f0f0"
        text_black = "black"
        border_color = "black"
        
        style.configure("TFrame", background=bg_white)
        style.configure("TLabel", background=bg_white, foreground=text_black, font=("Segoe UI", 10))
        style.configure("Title.TLabel", background=bg_white, foreground=text_black, font=("Segoe UI", 14, "bold"))
        style.configure("Status.TLabel", background=bg_white, foreground=text_black, font=("Segoe UI", 11, "bold"))
        style.configure("Coords.TLabel", background=bg_gray, foreground=text_black, font=("Consolas", 12))
        
        style.configure("TButton", 
                       background=bg_gray, 
                       foreground=text_black, 
                       font=("Segoe UI", 10, "bold"),
                       padding=(15, 8),
                       bordercolor=border_color)
        style.map("TButton",
                 background=[("active", "#d0d0d0"), ("pressed", "#c0c0c0")])
        
        style.configure("TCheckbutton", 
                       background=bg_white, 
                       foreground=text_black,
                       font=("Segoe UI", 10))
        style.map("TCheckbutton",
                 background=[("active", bg_white)])
        
        style.configure("TCombobox", 
                       fieldbackground=bg_white,
                       background=bg_white,
                       foreground=text_black)
        
    def create_widgets(self):
        """Create all GUI widgets"""
        main_frame = ttk.Frame(self.root, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Title
        title_label = ttk.Label(main_frame, text="AUTOCLICKER", style="Title.TLabel")
        title_label.pack(pady=(0, 15))
        
        # Interval settings frame
        interval_frame = ttk.Frame(main_frame)
        interval_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(interval_frame, text="Click Interval:").pack(side=tk.LEFT)
        
        # Interval entry
        self.interval_var = tk.StringVar(value="100")
        self.interval_entry = tk.Entry(interval_frame, 
                                        textvariable=self.interval_var,
                                        width=8,
                                        bg="white",
                                        fg="black",
                                        insertbackground="black",
                                        font=("Segoe UI", 10),
                                        relief="solid",
                                        borderwidth=1)
        self.interval_entry.pack(side=tk.LEFT, padx=(10, 5))
        
        # Unit selector
        self.unit_var = tk.StringVar(value="ms")
        self.unit_combo = ttk.Combobox(interval_frame, 
                                        textvariable=self.unit_var,
                                        values=["ms", "seconds"],
                                        width=8,
                                        state="readonly")
        self.unit_combo.pack(side=tk.LEFT)
        
        # Buttons frame
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=15)
        
        self.start_btn = ttk.Button(button_frame, text="START", command=self.start_clicking)
        self.start_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 5))
        
        self.stop_btn = ttk.Button(button_frame, text="STOP", command=self.stop_clicking)
        self.stop_btn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(5, 0))
        self.stop_btn.state(["disabled"])
        
        # Hotkey info
        hotkey_label = ttk.Label(main_frame, text="Hotkey: F9 to toggle start/stop")
        hotkey_label.pack(pady=5)
        
        # Status indicator
        self.status_var = tk.StringVar(value="Status: IDLE")
        self.status_label = ttk.Label(main_frame, textvariable=self.status_var, style="Status.TLabel")
        self.status_label.pack(pady=5)
        
        # Separator
        separator = tk.Frame(main_frame, height=1, bg="black")
        separator.pack(fill=tk.X, pady=10)
        
        # Mouse position toggle
        self.position_var = tk.BooleanVar(value=False)
        self.position_check = ttk.Checkbutton(main_frame, 
                                               text="Show Mouse Position",
                                               variable=self.position_var,
                                               command=self.toggle_position_display)
        self.position_check.pack(pady=5)
        
        # Coordinates display frame
        self.coords_frame = tk.Frame(main_frame, bg="#f0f0f0", padx=15, pady=8)
        
        self.coords_var = tk.StringVar(value="X: ----  Y: ----")
        self.coords_label = ttk.Label(self.coords_frame, 
                                       textvariable=self.coords_var, 
                                       style="Coords.TLabel")
        self.coords_label.pack()
        
    def get_interval_seconds(self):
        """Get the click interval in seconds"""
        try:
            interval = float(self.interval_var.get())
            if interval <= 0:
                interval = 1  # Minimum 1ms or 1 second depending on unit
            if self.unit_var.get() == "ms":
                return interval / 1000.0
            return interval
        except ValueError:
            return 0.1  # Default to 100ms
    
    def click_loop(self):
        """
        Main clicking loop with precise timing.
        
        How it works:
        1. Cache the interval at start (so we don't parse strings every loop)
        2. Use perf_counter() for precise time measurement
        3. Calculate the next click time and sleep until then
        4. This compensates for any time taken by the click itself
        """
        interval = self.cached_interval
        next_click_time = time.perf_counter()
        
        while self.clicking:
            # Perform the click
            self.mouse.click(Button.left)
            
            # Calculate when the next click should happen
            next_click_time += interval
            
            # Calculate how long to sleep (accounting for time already passed)
            sleep_time = next_click_time - time.perf_counter()
            
            # Only sleep if we haven't already passed the next click time
            if sleep_time > 0:
                time.sleep(sleep_time)
            else:
                # If we're behind schedule, reset the timing
                next_click_time = time.perf_counter()
    
    def start_clicking(self):
        """Start the autoclicker"""
        if not self.clicking:
            # Cache the interval before starting (avoids parsing every loop)
            self.cached_interval = self.get_interval_seconds()
            
            self.clicking = True
            self.click_thread = threading.Thread(target=self.click_loop, daemon=True)
            self.click_thread.start()
            
            # Update UI
            self.status_var.set("Status: CLICKING")
            self.start_btn.state(["disabled"])
            self.stop_btn.state(["!disabled"])
            self.interval_entry.configure(state="disabled")
            self.unit_combo.configure(state="disabled")
    
    def stop_clicking(self):
        """Stop the autoclicker"""
        if self.clicking:
            self.clicking = False
            
            # Update UI
            self.status_var.set("Status: IDLE")
            self.start_btn.state(["!disabled"])
            self.stop_btn.state(["disabled"])
            self.interval_entry.configure(state="normal")
            self.unit_combo.configure(state="readonly")
    
    def toggle_clicking(self):
        """Toggle between start and stop"""
        if self.clicking:
            self.stop_clicking()
        else:
            self.start_clicking()
    
    def toggle_position_display(self):
        """Toggle the mouse position display"""
        self.show_position = self.position_var.get()
        
        if self.show_position:
            self.coords_frame.pack(pady=5)
            self.start_position_tracking()
        else:
            self.coords_frame.pack_forget()
            self.show_position = False
    
    def start_position_tracking(self):
        """Start tracking mouse position using tkinter's after() for thread safety"""
        def update_position():
            if self.show_position:
                pos = self.mouse.position
                self.coords_var.set(f"X: {pos[0]:>5}  Y: {pos[1]:>5}")
                # Schedule next update in 50ms
                self.root.after(50, update_position)
        
        # Start the update loop
        update_position()
    
    def on_key_press(self, key):
        """Handle keyboard events for hotkey"""
        if key == Key.f9:
            # Use after() to safely update UI from another thread
            self.root.after(0, self.toggle_clicking)
    
    def start_keyboard_listener(self):
        """Start the global keyboard listener for hotkeys"""
        self.keyboard_listener = KeyboardListener(on_press=self.on_key_press)
        self.keyboard_listener.daemon = True
        self.keyboard_listener.start()
    
    def on_close(self):
        """Clean up when closing the application"""
        self.clicking = False
        self.show_position = False
        if self.keyboard_listener:
            self.keyboard_listener.stop()
        self.root.destroy()
    
    def run(self):
        """Start the application"""
        self.root.mainloop()


if __name__ == "__main__":
    app = Autoclicker()
    app.run()
