"""
       Author: Joell Preu
       Date:   2025-03-11

       The graphic user interface of the debugging software. For more
       information, head over to debugger.py
"""

import ttkbootstrap as ttk
from ttkbootstrap.style import Style

# Entry Categories
CATEGORIES = {'B': "BLOCKS",              # Block category
               'W': "SWITCHES",           # Switch category
               'K': "CROSS SWITCHES"}     # Cross-Switch category

# GUI constants
THEME = "flatly"                          # theme from TTKBootstrap
WINDOW_TITLE = "Debugger Tool"            # Window title
WINDOW_SIZE = "900x500"                   # Window size
MIN_WINDOW_SIZE = (700, 400)              # Minimum window size
BUTTONS_PER_ROW = 6

root = None
notebook = None
buttons = {}


def create_tab(category, allocation_map, set_bit):
    """Create the tab and wire its buttons to the given callback."""

    # Create frame with title and labels
    frame = ttk.Frame(notebook, padding=20)
    notebook.add(frame, text=CATEGORIES[category])
    frame.pack_propagate(False)

    title = ttk.Label(
        frame, text=f"{CATEGORIES[category]} DEBUGGING", font=("Arial", 16, "bold"), anchor="center"
    )
    title.pack(pady=10)

    gpio_frame = ttk.Frame(frame, padding=15)
    gpio_frame.pack(expand=True, fill="both", padx=10, pady=10)

    category_entries = [name for name in allocation_map if name.startswith(category)]
    # Display each category in reverse allocation order.
    for index, name in enumerate(reversed(category_entries)):
        row, column = divmod(index, BUTTONS_PER_ROW)
        direction = None if name.startswith("B") else "left"
        button = ttk.Button(
            gpio_frame,
            text=f"{name}: OFF",
            width=12,
            command=lambda n=name, d=direction: set_bit(n, d),
            style="Off.TButton",
            takefocus=False,
        )
        if direction is not None:
            button.bind("<Button-3>", lambda event, n=name: set_bit(n, "right"))

        button.grid(row=row * 2 + 1, column=column, padx=5, pady=5, sticky="nsew")
        buttons[name] = button

    for column in range(BUTTONS_PER_ROW):
        gpio_frame.grid_columnconfigure(column, weight=1)


def update_button(name, new_state):
    """Show the current state in the button text and style."""
    style = "Off.TButton" if new_state == "off" else "On.TButton"
    buttons[name].config(text=f"{name}: {new_state.upper()}", style=style)


def on_exit(reset):
    """Reset the simulated outputs before destroying the window."""
    global root
    if root is not None:
        try:
            reset()
        finally:
            root.quit()
            root.destroy()
            root = None
            buttons.clear()


def initialize(allocation_map, set_bit, reset):
    """Set up the window, styles and category tabs."""
    global root, notebook
    # GUI style
    style = Style(theme=THEME)
    # On-Button style configuration
    style.configure(
        "On.TButton", font=("Arial", 12, "bold"), foreground="#FFFFFF", background="#27AE60"
    )
    # Off-Button style configuration
    style.configure(
        "Off.TButton", font=("Arial", 12, "bold"), foreground="#FFFFFF", background="#E74C3C"
    )
    # GUI Frame configuration
    style.configure("TFrame", background="#F2F4F4")

    # Window style configuration
    root = style.master
    root.title(f"{WINDOW_TITLE} (simulation)")
    root.geometry(WINDOW_SIZE)
    root.minsize(*MIN_WINDOW_SIZE)
    notebook = ttk.Notebook(root)
    notebook.pack(expand=True, fill="both", padx=15, pady=15)

    for category in CATEGORIES:
        create_tab(category, allocation_map, set_bit)

    root.protocol("WM_DELETE_WINDOW", lambda: on_exit(reset))
