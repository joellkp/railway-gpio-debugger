"""
       Author: Joell Preu
       Date:   2025-03-11

       The graphic user interface of the debugging software. For more
       information, head over to Debugger.py
"""

import math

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

root = None
notebook = None
buttons = {}


def create_tab(category, allocation_map, set_bit):
    """
    Creates a tab of the given category.
    Args:
        category: Category of the tab. Taken from the constant.
    """

    # Create frame with title and labels
    frame = ttk.Frame(notebook, padding=20)
    notebook.add(frame,
                  text=f"{CATEGORIES[category]}")
    frame.pack_propagate(False)

    title = ttk.Label(frame,
                       text=f"{CATEGORIES[category]} DEBUGGING",
                       font=("Arial", 16, "bold"),
                       anchor="center")
    title.pack(pady=10)

    gpio_frame = ttk.Frame(frame, padding=15)
    gpio_frame.pack(expand=True,
                     fill="both",
                     padx=10,
                     pady=10)

    category_entries = []
    for name in allocation_map.keys():
        if name.startswith(category):
            category_entries.append(name)

    # Counter for all found entries to line them into frame
    count = len(category_entries)

    # Create each button of category for all found category entries.
    # Allowing 6 buttons per line.
    for row in range(math.ceil(count / 6)):
        for col in range(6 if count >= 6 else count):
            name = category_entries[count-1]

            # Button configuration
            button = ttk.Button(
                gpio_frame,
                text=f"{name}: OFF",
                width=12,
                command=lambda n=name: set_bit(n, None if
                n.startswith("B") else 'left'),
                style="Off.TButton",
                takefocus=False
            )
            if not name.startswith("B"):
                # Right-click function for switch-buttons.
                button.bind("<Button-3>", lambda event, n=name:
                set_bit(n, 'right'))

            # Button grid configuration
            button.grid(row=row * 2 + 1,
                        column=col,
                        padx=5,
                        pady=5,
                        sticky="nsew")
            buttons[name] = button

            count = count - 1

    # Dynamic weights for lines for better visuality
    for col_index in range(6):
        gpio_frame.grid_columnconfigure(col_index,
                                        weight=1)


def update_button(name, new_state):
    """
    Updates the button style of the GUI.
    Args:
        name: The name of the button.
        new_state: The new button state.
    """
    buttons[name].config(text=f"{name}: {new_state.upper()}",
                              style="Off.TButton" if new_state == "off"
                             else "On.TButton")


def on_exit(reset):
    """
    Resets all GPIO registers on exit and safe destroys the window root.
    """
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
    """
    Initializes the GUI by creating a tab for each category.
    """
    global root, notebook
    # GUI style
    style = Style(theme=THEME)
    # On-Button style configuration
    style.configure("On.TButton",
                      font=("Arial", 12, "bold"),
                      foreground="#FFFFFF",
                      background="#27AE60")
    # Off-Button style configuration
    style.configure("Off.TButton",
                      font=("Arial", 12, "bold"),
                      foreground="#FFFFFF",
                      background="#E74C3C")
    # GUI Frame configuration
    style.configure("TFrame",
                      background="#F2F4F4")

    # Window style configuration
    root = style.master
    root.title(f"{WINDOW_TITLE} (simulation)")
    root.geometry(WINDOW_SIZE)
    root.minsize(*MIN_WINDOW_SIZE)
    notebook = ttk.Notebook(root)
    notebook.pack(expand=True,
                   fill="both",
                   padx=15,
                   pady=15)

    for category in CATEGORIES:
        create_tab(category, allocation_map, set_bit)

    root.protocol("WM_DELETE_WINDOW", lambda: on_exit(reset))
