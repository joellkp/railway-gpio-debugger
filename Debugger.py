#!/usr/bin/python
"""
    Author: Joell Preu
    Date:    2025-03-11

    Debugging Software for MCP23017 running via a Raspberry Pi and using
    the I2C Bus to manage the registers. It uses a clear visibility user
    interface to make the debugging as simple as possible. Allocation
    tables in textfiles made by the user of this software are required
    in order to use this software.
    The User Interface contains a simple buttongrid and visual feedback.
    Switch-buttons have the additional rightclick functionality to
    switch between a left and right state.
"""

try:
    import smbus
    import threading
    import I2CAddresses as i2c # I2C Constants
    import DebuggerGUI as dgui    # GUI for the Debugger
    import os
    import warnings
except RuntimeError:
    print("smbus, DebuggerGUI oder I2CAddresses nicht gefunden.")

bus = smbus.SMBus(1)              # I2C Bus
allocation_map = {}               # Allocated entries of textfiles
state_map = {}                    # State map of current saved states
initialized_set = set()           # Set of all found mux-reg combinations
current_port_values = {}          # Saved current GPIO bus values

def read_and_allocate():
    """
    Reads and allocates all found textfiles starting with the name
    "allocation" and puts them into variables. Allocation maps require
    a strict order of arguments to have the entry register.
    Corrupted lines will be skipped.
    Examples:
          Switches and cross-switches require 6 arguments.
          One additional over blocks for left and right pins.
        Each type requires a different starting letter for the name.
        W - Switches, K - Cross-Switches, B - Blocks.

        Name Mux Bus GPIO Left Right
        W02 0x04 0x25 0x12 0x04 0x08

        Similarly, for blocks:

        Name Mux Bus GPIO Pin
        B04 0x04 0x23 0x12 0x01
    """
    for file in os.listdir("."):
        if file.endswith(".txt") & file.startswith("allocation"):
            with open(file, "r") as f:
                for line in f:

                    # Skipping empty and comment lines
                    if line.startswith("#"):
                        continue
                    # Split the line into separate arguments
                    value = line.split()
                    if not value:
                        continue

                    name = value[0]

                    try:
                        # Creates the entry with split arguments
                        if line.startswith('W') | line.startswith('K'):
                            entry = {'mux': int(value[1], 16),
                                      'reg': int(value[2], 16),
                                      'gpio': int(value[3], 16),
                                      'left': int(value[4], 16),
                                      'right': int(value[5], 16)}
                        elif line.startswith('B'):
                            entry = {'mux': int(value[1], 16),
                                      'reg': int(value[2], 16),
                                      'gpio': int(value[3], 16),
                                      'pin': int(value[4], 16)}
                        else:
                            continue
                    except Exception as e:
                        warnings.warn(f"Zeile '{line}' ungültig und"
                        f"übersprungen. Fehler: {e}")
                        continue

                    # Check for starting letter
                    if not name.startswith(tuple(dgui.
                    CATEGORIES.keys())):
                        warnings.warn(f"Zeile '{line}' ungültig und"
                        f"bersprungen. Bezeichnung muss mit B, W, oder"
                        f"K beginnen.")
                        continue

                    # Check if name already exists. No duplicates.
                    if name in allocation_map:
                        warnings.warn(f"Eintrag '{name}' wurde als"
                        f"Duplikat festgestellt und könnte zu Problemen"
                        f"führen.", RuntimeWarning )

                    # Saves the entry with default state off
                    allocation_map[name] = entry
                    state_map[name] = 'off'


def reset():
    """
    Resets all mux and bus register combinations and sets each IODIR to
    "output" as well as resets each GPIO register.
    """
    print("reset")
    for mux, reg in initialized_set:
        bus.write_byte(0x70, mux)
        bus.write_byte_data(reg, i2c.IODIRA, 0x00)
        bus.write_byte_data(reg, i2c.IODIRB, 0x00)
        if reg == 0x23:
            bus.write_byte_data(reg, i2c.GPIOA, 0xff)
            bus.write_byte_data(reg, i2c.GPIOB, 0xff)
        else:
            bus.write_byte_data(reg, i2c.GPIOA, 0x00)
            bus.write_byte_data(reg, i2c.GPIOB, 0x00)


def initialize():
    """
    Initializes the debugger and prepares everything for the GUI.
    """
    read_and_allocate()

    # Finds all possible mux and bus register combinations and puts them
    # into the initialized set
    for name, entry in allocation_map.items():
        combo = (entry['mux'], entry['reg'])
        if combo not in initialized_set:
            initialized_set.add(combo)

    # Initializes for each mux and bus register combination GPIO a
    # default value of 0b0000000
    for mux, reg in initialized_set:
        current_port_values[(mux, reg, i2c.GPIOA)] = 0x00
        current_port_values[(mux, reg, i2c.GPIOB)] = 0x00

    reset()


def set_bit(name, arg):
    """
    Sets the specified bit upon button press.
    Args:
        name: Name of the button and entry.
        arg: (optional) For left and right distinction in Switches
    Examples:
        set_bit('W05', 'left') would set the left pin of Switch W05 and
        optionally clear the right pin if already set to right.
    """
    entry = allocation_map[name]
    mux, reg, gpio = entry['mux'], entry['reg'], entry['gpio']
    # Get current saved values
    current_state = state_map[name]
    current_gpio_values = current_port_values[(mux, reg, gpio)]

    # Case distinction for new state for button category since
    # switch-buttons allow a left and right-click
    if name.startswith("B"):
        new_state = 'on' if current_state == 'off' else 'off'
        pin = entry['pin']
    else:
        new_state = 'off' if current_state == arg else arg
        if not current_state == 'off':
            # If switch state is already set to left or right,
            # turns previous off
            clear_bit(name, entry[arg])
        pin = entry[arg]

    if new_state != 'off':
        # Set timer of 0.5 seconds to clear bit and stop power drainage
        if new_state != 'on':
            threading.Timer(0.5, clear_bit, [name, pin]).start()
        current_gpio_values |= pin

        # Set new values per I2C Bus
        print("set_bit", name, current_gpio_values)
        bus.write_byte(i2c.MUX, mux)
        bus.write_byte_data(reg, gpio, current_gpio_values)

        # Update GUI button to new state
        dgui.update_button(name, new_state)
    else:
        clear_bit(name, pin)

    # Set new bit and save new values
    current_port_values[(mux, reg, gpio)] = current_gpio_values
    state_map[name] = new_state


def clear_bit(name, pin):
    """
    Clears the specified GPIO register bit.
    Args:
        name: Name of the entry.
        pin: Pin of the entry's GPIO register which needs to be cleared.
    """
    # Get current saved values
    entry = allocation_map[name]
    mux, reg, gpio = entry['mux'], entry['reg'], entry['gpio']

    # Clear bit and save new values
    current_gpio_values = current_port_values[(mux, reg, gpio)]
    current_gpio_values &= ~pin
    current_port_values[(mux, reg, gpio)] = current_gpio_values
    state_map[name] = "off"

    # Set new values per I2C Bus
    print("clear_bit", name, current_gpio_values)
    bus.write_byte(i2c.MUX, mux)
    bus.write_byte_data(reg, gpio, current_gpio_values)

    # Update GUI button to new state
    dgui.update_button(name, "off")

initialize()
dgui.initialize()
dgui.root.mainloop()
